"""Envio, comparação e seleção transacional de propostas."""

import json

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.utils import timezone
from django.views import View

from accounts.membership import get_active_membership
from accounts.models import Organization, OrganizationMembership
from bidxchange.forms.proposals import ProposalForm
from bidxchange.models import Conversation, FavoriteSupplier, Proposal, Quote
from bidxchange.policies.proposals import can_submit_proposal
from bidxchange.presentation import format_brl, format_proposal_count
from bidxchange.routing import workspace_reverse
from bidxchange.services.proposals import select_winning_proposal, submit_proposal
from bidxchange.views.workspace import WorkspaceView


class ProposalListView(WorkspaceView):
    template_name = "bidxchange/workspace/section.html"
    active_section = "proposals"
    page_title = "Propostas"
    page_description = "Acompanhe ofertas, condições e resultados das negociações."

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        membership = get_active_membership(self.request)
        proposals = Proposal.objects.none()
        if membership:
            organization = membership.organization
            if organization.kind == Organization.Kind.INSTITUTION:
                proposals = Proposal.objects.filter(quote__institution=organization)
            else:
                proposals = Proposal.objects.filter(supplier=organization)

        proposals = proposals.exclude(status=Proposal.Status.SUPERSEDED).select_related(
            "supplier", "quote"
        )
        rows = tuple(
            {
                "cells": (
                    proposal.supplier.trade_name or proposal.supplier.legal_name,
                    proposal.quote.title,
                    format_brl(proposal.amount),
                    f"{proposal.delivery_date:%d/%m/%Y}",
                ),
                "status": proposal.get_status_display(),
                "tone": (
                    "success"
                    if proposal.status == Proposal.Status.SELECTED
                    else "primary"
                    if proposal.status == Proposal.Status.ACTIVE
                    else "neutral"
                ),
                "url": self.workspace_reverse(
                    "proposal-detail", kwargs={"proposal_id": proposal.pk}
                ),
            }
            for proposal in proposals
        )
        context.update(
            {
                "eyebrow": "Negociação",
                "columns": ("Fornecedor", "Cotação", "Valor", "Entrega"),
                "rows": rows,
                "empty_message": "Nenhuma proposta registrada para esta organização.",
                "is_demonstrative": False,
                "section_base_template": "bidxchange/proposals/base.html",
            }
        )
        return context


class ProposalSubmitView(LoginRequiredMixin, View):
    """Crie uma proposta ou preserve a anterior ao atualizar a oferta."""

    def post(self, request, quote_id):
        membership = get_active_membership(request)
        if not can_submit_proposal(membership):
            raise PermissionDenied
        quote = get_object_or_404(
            Quote.objects.select_related("institution"),
            pk=quote_id,
        )
        form = ProposalForm(request.POST, quote=quote)
        if not form.is_valid():
            if request.headers.get("Accept") == "application/json":
                return JsonResponse(
                    {"ok": False, "errors": form.errors.get_json_data()},
                    status=422,
                )
            from bidxchange.views.quotes import QuoteDetailView

            detail_view = QuoteDetailView(
                template_name="bidxchange/supplier/quotes/detail.html"
            )
            detail_view.setup(request, quote_id=quote.pk)
            detail_view.membership = membership
            detail_view.quote = quote
            detail_view.page_title = quote.title
            return detail_view.render_to_response(
                detail_view.get_context_data(proposal_form=form),
                status=422,
            )
        try:
            proposal, previous = submit_proposal(
                proposal=form.save(commit=False),
                quote=quote,
                supplier=membership.organization,
                actor=request.user,
                request=request,
            )
        except ValueError as exc:
            raise PermissionDenied from exc

        messages.success(
            request,
            "Proposta atualizada com sucesso."
            if previous
            else "Proposta enviada com sucesso.",
        )
        redirect_url = workspace_reverse(
            membership.organization,
            "proposal-detail",
            kwargs={"proposal_id": proposal.pk},
        )
        if request.headers.get("Accept") == "application/json":
            return JsonResponse({"ok": True, "redirect_url": redirect_url})
        return redirect(redirect_url)


class ProposalDetailView(WorkspaceView):
    template_name = "bidxchange/proposals/detail.html"
    active_section = "proposals"

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return super().dispatch(request, *args, **kwargs)
        self.membership = get_active_membership(request)
        self.proposal = self.get_proposal()
        self.page_title = f"Proposta · {self.proposal.supplier}"
        return super().dispatch(request, *args, **kwargs)

    def get_proposal(self):
        proposal = get_object_or_404(
            Proposal.objects.select_related("quote", "supplier", "submitted_by"),
            pk=self.kwargs["proposal_id"],
        )
        if not self.membership:
            raise Http404
        organization = self.membership.organization
        if (
            proposal.quote.institution_id != organization.id
            and proposal.supplier_id != organization.id
        ):
            raise Http404
        return proposal

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        organization = self.membership.organization
        is_institution = organization.kind == Organization.Kind.INSTITUTION
        conversation = Conversation.objects.filter(proposal=self.proposal).first()
        can_select = bool(
            is_institution
            and self.membership.role
            in {
                OrganizationMembership.Role.OWNER,
                OrganizationMembership.Role.APPROVER,
            }
            and self.proposal.status == Proposal.Status.ACTIVE
            and self.proposal.quote.status == Quote.Status.OPEN
        )
        can_compare = bool(
            is_institution
            and self.proposal.quote.proposals.filter(
                status__in=[Proposal.Status.ACTIVE, Proposal.Status.SELECTED]
            ).exists()
        )
        context.update(
            {
                "proposal": self.proposal,
                "page_description": (
                    f"Enviada para {self.proposal.quote.title} em "
                    f"{timezone.localtime(self.proposal.created_at):%d/%m/%Y, %H:%M}."
                ),
                "facts": (
                    ("Valor total", format_brl(self.proposal.amount)),
                    ("Entrega", f"{self.proposal.delivery_date:%d/%m/%Y}"),
                    ("Pagamento", self.proposal.payment_terms),
                    (
                        "Documento fiscal",
                        "Emite" if self.proposal.issues_tax_document else "Não emite",
                    ),
                ),
                "can_compare": can_compare,
                "comparison_cta_label": (
                    "Revisar e selecionar" if can_select else "Revisar comparação"
                ),
                "compare_url": (
                    self.workspace_reverse(
                        "proposal-compare",
                        kwargs={"quote_id": self.proposal.quote_id},
                    )
                    if is_institution
                    else ""
                ),
                "message_url": (
                    self.workspace_reverse(
                        "chat-thread", kwargs={"conversation_id": conversation.pk}
                    )
                    if conversation
                    else ""
                ),
                "is_favorite": bool(
                    is_institution
                    and FavoriteSupplier.objects.filter(
                        institution=organization,
                        supplier=self.proposal.supplier,
                    ).exists()
                ),
            }
        )
        return context


class ProposalCompareView(WorkspaceView):
    template_name = "bidxchange/proposals/compare.html"
    active_section = "proposals"
    page_title = "Comparar propostas"

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return super().dispatch(request, *args, **kwargs)
        self.membership = get_active_membership(request)
        if (
            not self.membership
            or self.membership.organization.kind != Organization.Kind.INSTITUTION
        ):
            raise PermissionDenied
        self.quote = get_object_or_404(
            Quote,
            pk=self.kwargs["quote_id"],
            institution=self.membership.organization,
        )
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        proposals = list(
            self.quote.proposals.filter(
                status__in=[Proposal.Status.ACTIVE, Proposal.Status.SELECTED]
            ).select_related("supplier")
        )
        for proposal in proposals:
            proposal.amount_display = format_brl(proposal.amount)
        today = timezone.localdate()
        comparison_data = [
            {
                "id": str(proposal.pk),
                "supplier": str(proposal.supplier),
                "amount": str(proposal.amount),
                "amount_display": format_brl(proposal.amount),
                "delivery_date": proposal.delivery_date.isoformat(),
                "delivery_display": proposal.delivery_date.strftime("%d/%m/%Y"),
                "delivery_days": max((proposal.delivery_date - today).days, 0),
                "issues_tax_document": proposal.issues_tax_document,
                "payment_terms": proposal.payment_terms,
                "brand": proposal.brand or "-",
                "status": proposal.status,
            }
            for proposal in proposals
        ]
        can_select = bool(
            self.quote.status == Quote.Status.OPEN
            and any(proposal.status == Proposal.Status.ACTIVE for proposal in proposals)
            and self.membership.role
            in {
                OrganizationMembership.Role.OWNER,
                OrganizationMembership.Role.APPROVER,
            }
        )
        proposal_count = len(proposals)
        proposal_count_label = format_proposal_count(proposal_count)
        proposal_state = "atual" if proposal_count == 1 else "atuais"
        context.update(
            {
                "quote": self.quote,
                "proposals": proposals,
                "comparison_data": comparison_data,
                "page_description": (
                    f"{self.quote.title} · {proposal_count_label} {proposal_state}."
                ),
                "can_select": can_select,
                "poll_create_url": self.workspace_reverse(
                    "poll-create",
                    kwargs={"quote_id": self.quote.pk},
                ),
            }
        )
        return context


class ProposalSelectView(LoginRequiredMixin, View):
    """Selecione a vencedora e abra a conversa em uma única transação."""

    def post(self, request, proposal_id):
        membership = get_active_membership(request)
        if not membership or membership.role not in {
            OrganizationMembership.Role.OWNER,
            OrganizationMembership.Role.APPROVER,
        }:
            raise PermissionDenied
        if request.POST.get("confirm_selection") != "1":
            messages.error(
                request,
                "Confirme explicitamente a proposta antes de concluir a seleção.",
            )
            proposal = get_object_or_404(
                Proposal.objects.select_related("quote"),
                pk=proposal_id,
                quote__institution=membership.organization,
            )
            return redirect(
                workspace_reverse(
                    membership.organization,
                    "proposal-compare",
                    kwargs={"quote_id": proposal.quote_id},
                )
            )

        raw_decision_context = request.POST.get("decision_context", "").strip()
        try:
            decision_context = (
                json.loads(raw_decision_context) if raw_decision_context else None
            )
        except json.JSONDecodeError:
            messages.error(
                request,
                "Não foi possível registrar os critérios da análise. "
                "Revise a comparação e tente novamente.",
            )
            proposal = get_object_or_404(
                Proposal.objects.select_related("quote"),
                pk=proposal_id,
                quote__institution=membership.organization,
            )
            return redirect(
                workspace_reverse(
                    membership.organization,
                    "proposal-compare",
                    kwargs={"quote_id": proposal.quote_id},
                )
            )

        try:
            _, conversation = select_winning_proposal(
                proposal_id=proposal_id,
                institution=membership.organization,
                actor=request.user,
                decision_context=decision_context,
                request=request,
            )
        except ValueError as exc:
            messages.error(request, str(exc))
            proposal = get_object_or_404(
                Proposal.objects.select_related("quote"),
                pk=proposal_id,
                quote__institution=membership.organization,
            )
            return redirect(
                workspace_reverse(
                    membership.organization,
                    "proposal-compare",
                    kwargs={"quote_id": proposal.quote_id},
                )
            )
        except (Proposal.DoesNotExist, Quote.DoesNotExist) as exc:
            raise Http404 from exc

        messages.success(
            request,
            "Proposta selecionada. A análise foi registrada e a conversa foi liberada.",
        )
        return redirect(
            workspace_reverse(
                membership.organization,
                "chat-thread",
                kwargs={"conversation_id": conversation.pk},
            )
        )
