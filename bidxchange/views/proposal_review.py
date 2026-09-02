"""Consulta e registro de avaliações de fornecedores."""

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect

from accounts.membership import get_active_membership
from accounts.models import Organization
from accounts.policies import can_decide
from bidxchange.forms.proposals import SupplierReviewForm
from bidxchange.models import Quote, SupplierReview
from bidxchange.selectors.proposals import completed_quotes_for, reviews_received_by
from bidxchange.services.proposals import save_supplier_review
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
            quotes = completed_quotes_for(membership.organization)
            reviews = {
                review.quote_id: review
                for review in SupplierReview.objects.filter(quote__in=quotes)
            }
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
        elif membership:
            rows = [
                {
                    "cells": (
                        review.quote.title,
                        str(review.supplier),
                        f"{review.rating} de 5",
                        f"Recebida em {review.created_at:%d/%m/%Y}",
                    ),
                    "status": "Recebida",
                    "tone": "success",
                }
                for review in reviews_received_by(membership.organization)
            ]
        context["rows"] = tuple(rows)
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
        self.quote = get_object_or_404(
            Quote.objects.select_related("winning_proposal__supplier"),
            pk=self.kwargs["quote_id"],
            institution=self.membership.organization,
            status=Quote.Status.CLOSED_WITH_WINNER,
            winning_proposal__isnull=False,
        )
        self.review = SupplierReview.objects.filter(quote=self.quote).first()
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
        save_supplier_review(
            review=form.save(commit=False),
            quote=self.quote,
            actor=request.user,
            request=request,
        )
        messages.success(request, "Avaliação salva.")
        return redirect(self.workspace_reverse("ratings"))
