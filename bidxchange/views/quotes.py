"""Fluxos persistentes de publicação e acompanhamento de cotações."""

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.shortcuts import redirect
from django.utils import timezone
from django.views import View

from accounts.membership import get_active_membership
from accounts.models import Organization, OrganizationMembership
from bidxchange.forms.proposals import ProposalForm
from bidxchange.forms.quotes import QuoteForm
from bidxchange.models import Quote
from bidxchange.policies.quotes import can_create_quote, can_manage_quote
from bidxchange.presentation import format_brl
from bidxchange.quote_presentation import format_quantity
from bidxchange.routing import workspace_reverse
from bidxchange.selectors import quotes as quote_selector
from bidxchange.services import quotes as quote_service
from bidxchange.views.workspace import WorkspaceView


class QuoteListView(WorkspaceView):
    template_name = "bidxchange/workspace/section.html"
    active_section = "quotes"
    page_title = "Cotações"
    page_description = "Publique necessidades e acompanhe ofertas em um único lugar."

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        membership = get_active_membership(self.request)
        primary_label = ""
        primary_url = ""

        if membership and membership.organization.kind == Organization.Kind.INSTITUTION:
            if membership.role in {
                OrganizationMembership.Role.OWNER,
                OrganizationMembership.Role.REQUESTER,
            }:
                primary_label = "Nova cotação"
                primary_url = self.workspace_reverse("quote-create")
        quotes = quote_selector.list_quotes_for_membership(membership)
        rows = tuple(
            {
                "cells": (
                    quote.title,
                    quote.category.name,
                    timezone.localtime(quote.closes_at).strftime("%d/%m/%Y %H:%M"),
                    format_brl(quote.best_amount),
                ),
                "status": quote.get_status_display(),
                "tone": "primary" if quote.is_accepting_proposals else "neutral",
                "url": self.workspace_reverse(
                    "quote-detail", kwargs={"quote_id": quote.pk}
                ),
            }
            for quote in quotes
        )
        context.update(
            {
                "eyebrow": "Compras e oportunidades",
                "primary_label": primary_label,
                "primary_url": primary_url,
                "columns": ("Cotação", "Categoria", "Encerramento", "Melhor oferta"),
                "rows": rows,
                "empty_message": (
                    "Nenhuma cotação disponível para esta organização."
                    if membership
                    else "Sua conta ainda não pertence a uma organização."
                ),
                "is_demonstrative": False,
                "section_base_template": "bidxchange/quotes/base.html",
            }
        )
        return context


class QuoteCreateView(WorkspaceView):
    template_name = "bidxchange/quotes/form.html"
    active_section = "quotes"
    page_title = "Nova cotação"
    page_description = "Defina escopo, prazo e condições comerciais objetivas."

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return super().dispatch(request, *args, **kwargs)
        self.membership = get_active_membership(request)
        if not can_create_quote(self.membership):
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["form"] = kwargs.get("form", QuoteForm())
        return context

    def post(self, request, *args, **kwargs):
        form = QuoteForm(request.POST)
        if not form.is_valid():
            return self.render_to_response(self.get_context_data(form=form))

        quote = quote_service.create_quote(
            institution=self.membership.organization,
            actor=request.user,
            validated_data=form.cleaned_data,
            publish=request.POST.get("action") != "draft",
            ip_address=request.META.get("REMOTE_ADDR") or None,
        )

        messages.success(
            request,
            "Cotação salva como rascunho."
            if quote.status == Quote.Status.DRAFT
            else "Cotação publicada e aberta para propostas.",
        )
        return redirect(
            self.workspace_reverse("quote-detail", kwargs={"quote_id": quote.pk})
        )


class QuoteDetailView(WorkspaceView):
    template_name = "bidxchange/quotes/detail.html"
    active_section = "quotes"

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return super().dispatch(request, *args, **kwargs)
        self.membership = get_active_membership(request)
        self.quote = self.get_quote()
        self.page_title = self.quote.title
        return super().dispatch(request, *args, **kwargs)

    def get_quote(self):
        try:
            return quote_selector.get_quote_for_membership(
                quote_id=self.kwargs["quote_id"],
                membership=self.membership,
            )
        except Quote.DoesNotExist as exc:
            raise Http404 from exc

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        organization = self.membership.organization
        is_institution = organization.kind == Organization.Kind.INSTITUTION
        detail_state = quote_selector.get_quote_detail_state(
            quote=self.quote,
            organization=organization,
        )
        current_proposal = detail_state["current_proposal"]
        context.update(
            {
                "quote": self.quote,
                "quantity_display": format_quantity(
                    self.quote.quantity, self.quote.unit
                ),
                "page_description": (
                    f"{self.quote.code} · encerra em "
                    f"{timezone.localtime(self.quote.closes_at):%d/%m/%Y, %H:%M}."
                ),
                "facts": (
                    ("Categoria", self.quote.category.name),
                    (
                        "Quantidade",
                        format_quantity(self.quote.quantity, self.quote.unit),
                    ),
                    ("Entrega limite", f"{self.quote.delivery_deadline:%d/%m/%Y}"),
                    ("Propostas", str(detail_state["active_proposal_count"])),
                    ("Melhor valor", format_brl(detail_state["best_amount"])),
                ),
                "is_institution": is_institution,
                "can_manage_quote": bool(
                    is_institution
                    and self.membership.role
                    in {
                        OrganizationMembership.Role.OWNER,
                        OrganizationMembership.Role.REQUESTER,
                    }
                ),
                "can_compare": (
                    is_institution and detail_state["has_active_proposals"]
                ),
                "compare_url": (
                    self.workspace_reverse(
                        "proposal-compare", kwargs={"quote_id": self.quote.pk}
                    )
                    if is_institution
                    else ""
                ),
                "can_submit_proposal": bool(
                    not is_institution
                    and self.membership.role
                    in {
                        OrganizationMembership.Role.OWNER,
                        OrganizationMembership.Role.REQUESTER,
                    }
                    and self.quote.is_accepting_proposals
                ),
                "current_proposal": current_proposal,
                "proposal_form": kwargs.get("proposal_form")
                or ProposalForm(
                    quote=self.quote,
                    initial=(
                        {
                            "amount": current_proposal.amount,
                            "delivery_date": current_proposal.delivery_date,
                            "payment_terms": current_proposal.payment_terms,
                            "brand": current_proposal.brand,
                            "notes": current_proposal.notes,
                            "issues_tax_document": current_proposal.issues_tax_document,
                        }
                        if current_proposal
                        else None
                    ),
                ),
            }
        )
        return context


class QuoteUpdateView(WorkspaceView):
    template_name = "bidxchange/quotes/form.html"
    active_section = "quotes"
    page_title = "Editar cotação"
    page_description = "Revise o rascunho antes de publicar para os fornecedores."

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return super().dispatch(request, *args, **kwargs)
        self.membership = get_active_membership(request)
        if not self.membership or self.membership.role not in {
            OrganizationMembership.Role.OWNER,
            OrganizationMembership.Role.REQUESTER,
        }:
            raise PermissionDenied
        try:
            self.quote = quote_selector.get_editable_draft_quote(
                quote_id=self.kwargs["quote_id"],
                institution=self.membership.organization,
            )
        except Quote.DoesNotExist as exc:
            raise Http404 from exc
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            {
                "quote": self.quote,
                "form": kwargs.get("form", QuoteForm(instance=self.quote)),
            }
        )
        return context

    def post(self, request, *args, **kwargs):
        form = QuoteForm(request.POST, instance=self.quote)
        if not form.is_valid():
            return self.render_to_response(self.get_context_data(form=form))
        try:
            quote = quote_service.update_draft_quote(
                quote_id=self.quote.pk,
                institution=self.membership.organization,
                actor=request.user,
                validated_data=form.cleaned_data,
                publish=request.POST.get("action") == "publish",
                ip_address=request.META.get("REMOTE_ADDR") or None,
            )
        except Quote.DoesNotExist as exc:
            raise Http404 from exc

        messages.success(
            request,
            "Cotação publicada."
            if quote.status == Quote.Status.OPEN
            else "Rascunho atualizado.",
        )
        return redirect(
            self.workspace_reverse("quote-detail", kwargs={"quote_id": quote.pk})
        )


class QuoteCloseView(LoginRequiredMixin, View):
    """Encerre uma cotação sem vencedor usando somente POST."""

    def post(self, request, quote_id):
        membership = get_active_membership(request)
        try:
            quote = quote_selector.get_quote_by_id(quote_id)
        except Quote.DoesNotExist as exc:
            raise Http404 from exc
        if not can_manage_quote(membership, quote):
            raise PermissionDenied
        try:
            quote = quote_service.close_quote(
                quote_id=quote_id,
                institution=membership.organization,
                actor=request.user,
                ip_address=request.META.get("REMOTE_ADDR") or None,
            )
        except Quote.DoesNotExist as exc:
            raise Http404 from exc

        messages.success(request, "Cotação encerrada.")
        return redirect(
            workspace_reverse(
                membership.organization,
                "quote-detail",
                kwargs={"quote_id": quote.pk},
            )
        )
