"""Envio, comparação e seleção transacional de propostas."""

import json

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.http import Http404, JsonResponse
from django.shortcuts import redirect
from django.utils import timezone
from django.views import View

from accounts.membership import get_active_membership
from accounts.models import Organization, OrganizationMembership
from bidxchange.forms.proposals import ProposalForm
from bidxchange.models import Proposal, Quote
from bidxchange.policies.proposals import (
    can_configure_decision_criteria,
    can_submit_proposal,
)
from bidxchange.presentation import format_brl, format_proposal_count
from bidxchange.routing import workspace_reverse
from bidxchange.selectors import proposals as proposal_selector
from bidxchange.services import proposals as proposal_service
from bidxchange.views.pagination import paginate
from bidxchange.views.workspace import WorkspaceView


class ProposalListView(WorkspaceView):
    template_name = "bidxchange/workspace/section.html"
    active_section = "proposals"
    page_title = "Propostas"
    page_description = "Acompanhe ofertas, condições e resultados das negociações."

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        membership = get_active_membership(self.request)
        page, page_query_prefix = paginate(
            self.request, proposal_selector.list_proposals_for_membership(membership)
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
            for proposal in page.object_list
        )
        context.update(
            {
                "eyebrow": "Negociação",
                "columns": ("Fornecedor", "Cotação", "Valor", "Entrega"),
                "rows": rows,
                "page_obj": page,
                "page_query_prefix": page_query_prefix,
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
        try:
            quote = proposal_selector.get_quote_for_submission(quote_id)
        except Quote.DoesNotExist as exc:
            raise Http404 from exc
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
            proposal, previous = proposal_service.submit_proposal(
                validated_data=form.cleaned_data,
                quote=quote,
                supplier=membership.organization,
                actor=request.user,
                ip_address=request.META.get("REMOTE_ADDR") or None,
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
        try:
            return proposal_selector.get_proposal_for_membership(
                proposal_id=self.kwargs["proposal_id"],
                membership=self.membership,
            )
        except Proposal.DoesNotExist as exc:
            raise Http404 from exc

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        organization = self.membership.organization
        is_institution = organization.kind == Organization.Kind.INSTITUTION
        detail_state = proposal_selector.get_proposal_detail_state(
            proposal=self.proposal,
            institution=organization if is_institution else None,
        )
        conversation = detail_state["conversation"]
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
        can_compare = bool(is_institution and detail_state["has_comparable_proposals"])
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
                "is_favorite": detail_state["is_favorite"],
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
        try:
            self.quote = proposal_selector.get_quote_for_comparison(
                quote_id=self.kwargs["quote_id"],
                institution=self.membership.organization,
            )
        except Quote.DoesNotExist as exc:
            raise Http404 from exc
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        proposals = proposal_selector.list_comparison_proposals(self.quote)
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
        can_edit_criteria = bool(
            self.quote.status == Quote.Status.OPEN
            and can_configure_decision_criteria(self.membership, self.quote)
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
                "decision_preferences": proposal_service.quote_decision_preferences(
                    self.quote
                ),
                "can_edit_criteria": can_edit_criteria,
                "criteria_url": self.workspace_reverse(
                    "proposal-criteria",
                    kwargs={"quote_id": self.quote.pk},
                ),
                "poll_create_url": self.workspace_reverse(
                    "poll-create",
                    kwargs={"quote_id": self.quote.pk},
                ),
            }
        )
        return context


class ProposalCriteriaView(LoginRequiredMixin, View):
    """Salve os critérios de escolha da instituição para a cotação."""

    def post(self, request, quote_id):
        membership = get_active_membership(request)
        if (
            not membership
            or membership.organization.kind != Organization.Kind.INSTITUTION
        ):
            raise PermissionDenied
        try:
            quote = proposal_selector.get_quote_for_comparison(
                quote_id=quote_id,
                institution=membership.organization,
            )
        except Quote.DoesNotExist as exc:
            raise Http404 from exc
        if not can_configure_decision_criteria(membership, quote):
            raise PermissionDenied
        try:
            preferences = json.loads(request.body or b"null")
        except (json.JSONDecodeError, UnicodeDecodeError):
            return JsonResponse(
                {"ok": False, "error": "Os critérios da comparação são inválidos."},
                status=400,
            )
        try:
            quote = proposal_service.save_quote_decision_preferences(
                quote_id=quote.pk,
                institution=membership.organization,
                actor=request.user,
                preferences=preferences,
                ip_address=request.META.get("REMOTE_ADDR") or None,
            )
        except ValueError as exc:
            return JsonResponse({"ok": False, "error": str(exc)}, status=400)
        return JsonResponse(
            {
                "ok": True,
                "preferences": proposal_service.quote_decision_preferences(quote),
            }
        )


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
            try:
                proposal = proposal_selector.get_selection_target(
                    proposal_id=proposal_id,
                    institution=membership.organization,
                )
            except Proposal.DoesNotExist as exc:
                raise Http404 from exc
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
            try:
                proposal = proposal_selector.get_selection_target(
                    proposal_id=proposal_id,
                    institution=membership.organization,
                )
            except Proposal.DoesNotExist as exc:
                raise Http404 from exc
            return redirect(
                workspace_reverse(
                    membership.organization,
                    "proposal-compare",
                    kwargs={"quote_id": proposal.quote_id},
                )
            )

        try:
            _, conversation = proposal_service.select_winning_proposal(
                proposal_id=proposal_id,
                institution=membership.organization,
                actor=request.user,
                decision_context=decision_context,
                ip_address=request.META.get("REMOTE_ADDR") or None,
            )
        except ValueError as exc:
            messages.error(request, str(exc))
            try:
                proposal = proposal_selector.get_selection_target(
                    proposal_id=proposal_id,
                    institution=membership.organization,
                )
            except Proposal.DoesNotExist as lookup_exc:
                raise Http404 from lookup_exc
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
