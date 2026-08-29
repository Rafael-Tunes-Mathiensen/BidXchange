"""Fluxos persistentes de publicacao e acompanhamento de cotacoes."""

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.db.models import Min, Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect
from django.utils import timezone
from django.views import View

from accounts.membership import get_active_membership
from accounts.models import Organization, OrganizationMembership
from bidxchange.forms.proposals import ProposalForm
from bidxchange.forms.quotes import QuoteForm
from bidxchange.models import Proposal, Quote
from bidxchange.policies.quotes import can_create_quote, can_manage_quote
from bidxchange.presentation import format_brl
from bidxchange.quote_presentation import format_quantity
from bidxchange.routing import workspace_reverse
from bidxchange.services.quotes import close_quote, create_quote, update_draft_quote
from bidxchange.views.workspace import WorkspaceView


class QuoteListView(WorkspaceView):
    template_name = "bidxchange/workspace/section.html"
    active_section = "quotes"
    page_title = "Cotações"
    page_description = "Publique necessidades e acompanhe ofertas em um único lugar."

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        membership = get_active_membership(self.request)
        quotes = Quote.objects.none()
        primary_label = ""
        primary_url = ""

        if membership and membership.organization.kind == Organization.Kind.INSTITUTION:
            quotes = Quote.objects.filter(institution=membership.organization)
            if membership.role in {
                OrganizationMembership.Role.OWNER,
                OrganizationMembership.Role.REQUESTER,
            }:
                primary_label = "Nova cotação"
                primary_url = self.workspace_reverse("quote-create")
        elif membership and membership.organization.kind == Organization.Kind.SUPPLIER:
            quotes = Quote.objects.filter(
                status=Quote.Status.OPEN,
                opens_at__lte=timezone.now(),
                closes_at__gt=timezone.now(),
                institution__is_active=True,
            )

        quotes = (
            quotes.select_related("category", "institution")
            .annotate(
                best_amount=Min(
                    "proposals__amount",
                    filter=Q(proposals__status=Proposal.Status.ACTIVE),
                )
            )
            .order_by("-created_at")
        )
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

        quote = create_quote(
            institution=self.membership.organization,
            actor=request.user,
            validated_data=form.cleaned_data,
            publish=request.POST.get("action") != "draft",
            request=request,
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
        quote = get_object_or_404(
            Quote.objects.select_related("institution", "category", "winning_proposal"),
            pk=self.kwargs["quote_id"],
        )
        if not self.membership:
            raise Http404
        organization = self.membership.organization
        if organization.kind == Organization.Kind.INSTITUTION:
            if quote.institution_id != organization.id:
                raise Http404
        elif not (
            quote.is_accepting_proposals
            or quote.proposals.filter(supplier=organization).exists()
        ):
            raise Http404
        return quote

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        organization = self.membership.organization
        is_institution = organization.kind == Organization.Kind.INSTITUTION
        active_proposals = self.quote.proposals.filter(status=Proposal.Status.ACTIVE)
        current_proposal = active_proposals.filter(supplier=organization).first()
        best_amount = active_proposals.aggregate(value=Min("amount"))["value"]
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
                    ("Propostas", str(active_proposals.count())),
                    ("Melhor valor", format_brl(best_amount)),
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
                "can_compare": is_institution and active_proposals.exists(),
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
        self.quote = get_object_or_404(
            Quote,
            pk=self.kwargs["quote_id"],
            institution=self.membership.organization,
            status=Quote.Status.DRAFT,
        )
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
            quote = update_draft_quote(
                quote_id=self.quote.pk,
                institution=self.membership.organization,
                actor=request.user,
                validated_data=form.cleaned_data,
                publish=request.POST.get("action") == "publish",
                request=request,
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
        quote = get_object_or_404(Quote, pk=quote_id)
        if not can_manage_quote(membership, quote):
            raise PermissionDenied
        try:
            quote = close_quote(
                quote_id=quote_id,
                institution=membership.organization,
                actor=request.user,
                request=request,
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
