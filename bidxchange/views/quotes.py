"""Fluxos persistentes de publicação e acompanhamento de cotações."""

from urllib.parse import urlencode
from uuid import UUID

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core import signing
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import Http404
from django.shortcuts import redirect
from django.utils import timezone
from django.views import View
from django.views.generic.edit import FormMixin

from accounts.membership import get_active_membership
from accounts.models import Organization, OrganizationMembership
from bidxchange.forms.proposals import ProposalForm
from bidxchange.forms.quotes import (
    QuoteDeadlineExtensionForm,
    QuoteForm,
    QuoteWizardForm,
)
from bidxchange.models import Quote
from bidxchange.policies.quotes import can_create_quote, can_manage_quote
from bidxchange.presentation import format_brl
from bidxchange.quote_presentation import format_quantity
from bidxchange.routing import workspace_reverse
from bidxchange.selectors import quotes as quote_selector
from bidxchange.services import quotes as quote_service
from bidxchange.views.pagination import paginate
from bidxchange.views.workspace import WorkspaceView

QUOTE_WIZARD_SIGNING_SALT = "bidxchange.quote-wizard"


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
        page, page_query_prefix = paginate(
            self.request, quote_selector.list_quotes_for_membership(membership)
        )
        rows = tuple(
            {
                "cells": (
                    quote.title,
                    quote.category.name,
                    timezone.localtime(quote.closes_at).strftime("%d/%m/%Y %H:%M"),
                    format_brl(quote_selector.get_best_eligible_amount(quote)),
                ),
                "status": quote.get_status_display(),
                "tone": "primary" if quote.is_accepting_proposals else "neutral",
                "url": self.workspace_reverse(
                    "quote-detail", kwargs={"quote_id": quote.pk}
                ),
            }
            for quote in page.object_list
        )
        context.update(
            {
                "eyebrow": "Compras e oportunidades",
                "primary_label": primary_label,
                "primary_url": primary_url,
                "columns": ("Cotação", "Categoria", "Encerramento", "Melhor oferta"),
                "rows": rows,
                "page_obj": page,
                "page_query_prefix": page_query_prefix,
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
    template_name = "bidxchange/institution/quotes/create.html"
    active_section = "quotes"
    page_title = "Nova cotação"
    page_description = "Organize sua necessidade, passo a passo."

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return super().dispatch(request, *args, **kwargs)
        self.membership = get_active_membership(request)
        if not can_create_quote(self.membership):
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        form = kwargs.get("form", QuoteWizardForm())
        organization_id = self.request.POST.get(
            "wizard_organization_id", str(self.membership.organization_id)
        )
        try:
            storage_organization_id = str(UUID(organization_id))
        except (ValueError, TypeError, AttributeError):
            storage_key = ""
        else:
            storage_key = (
                f"bidxchange:quote-wizard:v1:{self.request.user.pk}:"
                f"{storage_organization_id}"
            )
        context.update(
            {
                "form": form,
                "wizard_storage_key": storage_key,
                "wizard_organization_id": organization_id,
                "wizard_is_bound": form.is_bound,
                "wizard_draft_id": self.request.POST.get("wizard_draft_id", ""),
            }
        )
        return context

    def post(self, request, *args, **kwargs):
        form = QuoteWizardForm(request.POST)
        is_valid = form.is_valid()
        draft_id = request.POST.get("wizard_draft_id", "")
        if draft_id:
            try:
                draft_id = str(UUID(draft_id))
            except (ValueError, TypeError, AttributeError):
                form.add_error(
                    None,
                    "Não foi possível identificar este progresso. "
                    "Revise os campos e tente enviar a cotação novamente.",
                )
        organization_id = request.POST.get("wizard_organization_id")
        if organization_id is not None and organization_id != str(
            self.membership.organization_id
        ):
            form.add_error(
                None,
                "A organização ativa mudou durante o preenchimento. "
                "Volte à organização em que iniciou esta cotação antes de enviá-la. "
                "Os campos preenchidos foram preservados.",
            )
        if not is_valid or form.errors:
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
        redirect_url = self.workspace_reverse(
            "quote-detail", kwargs={"quote_id": quote.pk}
        )
        if draft_id:
            completion = signing.dumps(
                {
                    "user_id": str(request.user.pk),
                    "organization_id": str(self.membership.organization_id),
                    "quote_id": str(quote.pk),
                    "draft_id": draft_id,
                },
                salt=QUOTE_WIZARD_SIGNING_SALT,
            )
            redirect_url = (
                f"{redirect_url}?{urlencode({'wizard_completed': completion})}"
            )
        return redirect(redirect_url)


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
        completed_draft_id = self.get_completed_draft_id()
        if completed_draft_id:
            context["quote_wizard_completed_key"] = (
                f"bidxchange:quote-wizard:v1:{self.request.user.pk}:"
                f"{self.membership.organization_id}"
            )
            context["quote_wizard_completed_draft_id"] = completed_draft_id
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
                "can_view_history": (
                    is_institution
                    or current_proposal is not None
                    or self.quote.proposals.filter(supplier=organization).exists()
                ),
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

    def get_completed_draft_id(self):
        token = self.request.GET.get("wizard_completed")
        if not token:
            return None
        try:
            completion = signing.loads(
                token, salt=QUOTE_WIZARD_SIGNING_SALT, max_age=86400
            )
        except (signing.BadSignature, ValueError):
            return None
        expected_scope = {
            "user_id": str(self.request.user.pk),
            "organization_id": str(self.membership.organization_id),
            "quote_id": str(self.quote.pk),
        }
        if (
            not isinstance(completion, dict)
            or self.quote.institution_id != self.membership.organization_id
            or any(
                completion.get(key) != value for key, value in expected_scope.items()
            )
        ):
            return None
        try:
            return str(UUID(completion.get("draft_id")))
        except (ValueError, TypeError, AttributeError):
            return None


class QuoteHistoryView(WorkspaceView):
    template_name = "bidxchange/quotes/history.html"
    active_section = "quotes"
    page_title = "Histórico da cotação"

    def get(self, request, *args, **kwargs):
        membership = request.workspace_membership
        organization = membership.organization
        try:
            quote = quote_selector.get_quote_for_membership(
                quote_id=kwargs["quote_id"], membership=membership
            )
        except Quote.DoesNotExist as exc:
            raise Http404 from exc
        is_institution = organization.kind == Organization.Kind.INSTITUTION
        proposals = quote_selector.quote_history_proposals(
            quote=quote, organization=organization
        )
        page_obj, page_query_prefix = paginate(request, proposals)
        if not is_institution and not page_obj.paginator.count:
            raise Http404
        context = self.get_context_data(
            quote=quote,
            is_institution=is_institution,
            receiving_ended=quote.closes_at <= timezone.now(),
            page_obj=page_obj,
            page_query_prefix=page_query_prefix,
        )
        if is_institution and quote.winning_proposal_id:
            decision = quote_selector.get_recorded_quote_decision(quote)
            context.update(
                {
                    "winner": quote.winning_proposal,
                    "decision": decision,
                    "decision_snapshot": (
                        decision.metadata.get("decision_snapshot") if decision else None
                    ),
                }
            )
        return self.render_to_response(context)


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


class QuoteDeadlineExtensionView(FormMixin, WorkspaceView):
    template_name = "bidxchange/quotes/extend_deadline.html"
    form_class = QuoteDeadlineExtensionForm
    active_section = "quotes"
    page_title = "Prorrogar prazo"

    def dispatch(self, request, *args, **kwargs):
        self.membership = request.workspace_membership
        try:
            self.quote = quote_selector.get_quote_for_membership(
                quote_id=kwargs["quote_id"], membership=self.membership
            )
        except Quote.DoesNotExist as exc:
            raise Http404 from exc
        if not can_manage_quote(self.membership, self.quote):
            raise PermissionDenied
        if not self.quote.is_accepting_proposals:
            raise Http404
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        return super().get_context_data(
            quote=self.quote, quote_detail_url=self.get_success_url(), **kwargs
        )

    def get_success_url(self):
        return self.workspace_reverse(
            "quote-detail", kwargs={"quote_id": self.quote.pk}
        )

    def post(self, request, *args, **kwargs):
        form = self.get_form()
        if not form.is_valid():
            return self.form_invalid(form)
        try:
            quote_service.extend_quote_deadline(
                quote_id=self.quote.pk,
                institution=self.membership.organization,
                actor=request.user,
                closes_at=form.cleaned_data["closes_at"],
                ip_address=request.META.get("REMOTE_ADDR") or None,
            )
        except Quote.DoesNotExist as exc:
            raise Http404 from exc
        except ValidationError as exc:
            self.quote.refresh_from_db()
            form.add_error("closes_at", exc)
            return self.form_invalid(form)
        messages.success(request, "Prazo de recebimento prorrogado.")
        return self.form_valid(form)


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
