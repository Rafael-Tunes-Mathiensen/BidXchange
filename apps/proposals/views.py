"""Envio, comparacao e selecao transacional de propostas."""

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils import timezone
from django.views import View

from apps.accounts.membership import get_active_membership
from apps.accounts.models import Organization, OrganizationMembership
from apps.chat.models import Conversation
from apps.core.mixins import WorkspaceView
from apps.core.models import AuditEvent, Notification
from apps.core.presentation import format_brl
from apps.quotes.models import FavoriteSupplier, Quote

from .forms import ProposalForm
from .models import Proposal


def notify_organization(organization, *, title, description, kind, target_url=""):
    memberships = organization.memberships.filter(
        is_active=True,
        user__is_active=True,
    ).values_list("user_id", flat=True)
    Notification.objects.bulk_create(
        [
            Notification(
                recipient_id=user_id,
                title=title,
                description=description,
                kind=kind,
                target_url=target_url,
            )
            for user_id in memberships
        ]
    )


class ProposalListView(WorkspaceView):
    template_name = "workspace/section.html"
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
                "url": reverse("proposals:detail", kwargs={"proposal_id": proposal.pk}),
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
            }
        )
        return context


class ProposalSubmitView(LoginRequiredMixin, View):
    """Crie uma proposta ou preserve a anterior ao atualizar a oferta."""

    def post(self, request, quote_id):
        membership = get_active_membership(request)
        if (
            not membership
            or membership.organization.kind != Organization.Kind.SUPPLIER
            or membership.role
            not in {
                OrganizationMembership.Role.OWNER,
                OrganizationMembership.Role.REQUESTER,
            }
        ):
            raise PermissionDenied

        with transaction.atomic():
            quote = get_object_or_404(
                Quote.objects.select_for_update().select_related("institution"),
                pk=quote_id,
            )
            if not quote.is_accepting_proposals:
                raise PermissionDenied

            form = ProposalForm(request.POST, quote=quote)
            if not form.is_valid():
                for errors in form.errors.values():
                    for error in errors:
                        messages.error(request, error)
                return redirect("quotes:detail", quote_id=quote.pk)

            previous = (
                Proposal.objects.select_for_update()
                .filter(
                    quote=quote,
                    supplier=membership.organization,
                    status=Proposal.Status.ACTIVE,
                )
                .first()
            )
            if previous:
                previous.status = Proposal.Status.SUPERSEDED
                previous.save(update_fields=["status", "updated_at"])

            proposal = form.save(commit=False)
            proposal.quote = quote
            proposal.supplier = membership.organization
            proposal.submitted_by = request.user
            proposal.supersedes = previous
            proposal.status = Proposal.Status.ACTIVE
            proposal.full_clean()
            proposal.save()
            AuditEvent.objects.create(
                actor=request.user,
                action="proposal.submitted",
                target_type="proposals.Proposal",
                target_id=str(proposal.pk),
                metadata={"quote_id": str(quote.pk), "replaced": bool(previous)},
            )
            notify_organization(
                quote.institution,
                title="Nova proposta recebida",
                description=(
                    f"{membership.organization} enviou uma oferta para {quote.title}."
                ),
                kind="proposal.submitted",
                target_url=reverse("quotes:detail", kwargs={"quote_id": quote.pk}),
            )

        messages.success(
            request,
            "Proposta atualizada com sucesso."
            if previous
            else "Proposta enviada com sucesso.",
        )
        return redirect("proposals:detail", proposal_id=proposal.pk)


class ProposalDetailView(WorkspaceView):
    template_name = "proposals/detail.html"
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
                "compare_url": reverse(
                    "proposals:compare",
                    kwargs={"quote_id": self.proposal.quote_id},
                ),
                "message_url": (
                    reverse("chat:thread", kwargs={"conversation_id": conversation.pk})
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
    template_name = "proposals/compare.html"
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
        context.update(
            {
                "quote": self.quote,
                "proposals": proposals,
                "comparison_data": comparison_data,
                "page_description": (
                    f"{self.quote.title} · {len(proposals)} proposta(s) atual(is)."
                ),
                "can_select": can_select,
                "poll_create_url": reverse(
                    "core:poll-create",
                    kwargs={"quote_id": self.quote.pk},
                ),
            }
        )
        return context


class ProposalSelectView(LoginRequiredMixin, View):
    """Selecione a vencedora e abra a conversa em uma unica transacao."""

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
            return redirect("proposals:compare", quote_id=proposal.quote_id)

        with transaction.atomic():
            proposal = get_object_or_404(
                Proposal.objects.select_for_update().select_related(
                    "quote", "supplier"
                ),
                pk=proposal_id,
                quote__institution=membership.organization,
                status=Proposal.Status.ACTIVE,
            )
            quote = get_object_or_404(
                Quote.objects.select_for_update(),
                pk=proposal.quote_id,
                status=Quote.Status.OPEN,
            )
            Proposal.objects.filter(
                quote=quote,
                status=Proposal.Status.ACTIVE,
            ).exclude(pk=proposal.pk).update(status=Proposal.Status.REJECTED)
            proposal.status = Proposal.Status.SELECTED
            proposal.save(update_fields=["status", "updated_at"])
            quote.winning_proposal = proposal
            quote.status = Quote.Status.CLOSED_WITH_WINNER
            quote.closed_at = timezone.now()
            quote.save(
                update_fields=[
                    "winning_proposal",
                    "status",
                    "closed_at",
                    "updated_at",
                ]
            )
            conversation, _ = Conversation.objects.get_or_create(
                proposal=proposal,
                defaults={"opened_by": request.user},
            )
            AuditEvent.objects.create(
                actor=request.user,
                action="proposal.selected",
                target_type="proposals.Proposal",
                target_id=str(proposal.pk),
                metadata={"quote_id": str(quote.pk)},
            )
            notify_organization(
                proposal.supplier,
                title="Sua proposta foi selecionada",
                description=f"A proposta para {quote.title} foi escolhida.",
                kind="proposal.selected",
                target_url=reverse(
                    "chat:thread", kwargs={"conversation_id": conversation.pk}
                ),
            )

        messages.success(request, "Proposta selecionada e conversa liberada.")
        return redirect("chat:thread", conversation_id=conversation.pk)
