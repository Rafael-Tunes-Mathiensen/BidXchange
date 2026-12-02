"""Consulta e registro de avaliações de fornecedores."""

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.shortcuts import redirect

from accounts.membership import get_active_membership
from accounts.models import Organization
from accounts.policies import can_decide
from bidxchange.forms.proposals import SupplierReviewForm
from bidxchange.models import Quote
from bidxchange.selectors import proposals as proposal_selector
from bidxchange.services import proposals as proposal_service
from bidxchange.views.pagination import paginate
from bidxchange.views.workspace import SectionView, WorkspaceView


class RatingsView(SectionView):
    section_base_template = "bidxchange/proposals/base.html"
    active_section = "ratings"
    page_title = "Avaliações"
    page_description = "Registre e consulte a experiência após cada negociação."
    columns = ("Cotação", "Fornecedor", "Nota", "Situação")
    empty_message = "Nenhuma negociação concluída para avaliar."

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        membership = get_active_membership(self.request)
        rows = []
        if membership and membership.organization.kind == Organization.Kind.INSTITUTION:
            quotes, reviews = proposal_selector.list_completed_quotes_with_reviews(
                membership.organization
            )
            rows = [
                {
                    "cells": (
                        quote.title,
                        str(quote.winning_proposal.supplier),
                        (
                            f"{reviews[quote.pk].rating} de 5"
                            if quote.pk in reviews
                            else "-"
                        ),
                        ("Avaliada" if quote.pk in reviews else "Aguardando avaliação"),
                    ),
                    "status": "Concluída" if quote.pk in reviews else "Pendente",
                    "tone": "success" if quote.pk in reviews else "warning",
                    "url": self.workspace_reverse(
                        "rating-create", kwargs={"quote_id": quote.pk}
                    ),
                }
                for quote in quotes
            ]
        context["rows"] = tuple(rows)
        return context


class ReceivedReviewsView(WorkspaceView):
    """Avaliações recebidas pela organização fornecedora ativa."""

    template_name = "bidxchange/supplier/proposals/reviews.html"
    active_section = "ratings"
    page_title = "Avaliações recebidas"
    page_description = (
        "Veja as notas e os comentários das instituições após cada negociação."
    )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # A rota é exclusiva de fornecedores: a organização ativa sempre existe.
        supplier = get_active_membership(self.request).organization
        reviews = proposal_selector.reviews_received_by(supplier)
        page, page_query_prefix = paginate(self.request, reviews)
        context.update(
            {
                "reviews": page.object_list,
                "page_obj": page,
                "page_query_prefix": page_query_prefix,
                "review_summary": proposal_selector.review_summary(reviews),
                "rating_scale": range(1, 6),
            }
        )
        return context


class RatingCreateView(WorkspaceView):
    template_name = "bidxchange/proposals/review_form.html"
    active_section = "ratings"
    page_title = "Avaliar fornecedor"
    page_description = "Registre a experiência da negociação concluída."

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return super().dispatch(request, *args, **kwargs)
        self.membership = get_active_membership(request)
        if not can_decide(self.membership):
            raise PermissionDenied
        try:
            self.quote, self.review = proposal_selector.get_reviewable_quote(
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
                "review_form": getattr(
                    self,
                    "review_form",
                    SupplierReviewForm(instance=self.review),
                ),
            }
        )
        return context

    def post(self, request, *args, **kwargs):
        form = SupplierReviewForm(request.POST, instance=self.review)
        if not form.is_valid():
            self.review_form = form
            return self.render_to_response(self.get_context_data())
        proposal_service.save_supplier_review(
            validated_data=form.cleaned_data,
            quote=self.quote,
            actor=request.user,
            review=self.review,
            ip_address=request.META.get("REMOTE_ADDR") or None,
        )
        messages.success(request, "Avaliação salva.")
        return redirect(self.workspace_reverse("ratings"))
