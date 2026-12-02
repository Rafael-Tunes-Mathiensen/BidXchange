"""Consultas reutilizáveis do domínio de propostas e avaliações."""

from django.db.models import Avg, Count, Max
from django.utils import timezone

from accounts.models import Organization
from bidxchange.models import (
    Conversation,
    FavoriteSupplier,
    Proposal,
    Quote,
    SupplierReview,
)


def completed_quotes_for(institution):
    return Quote.objects.filter(
        institution=institution,
        status=Quote.Status.CLOSED_WITH_WINNER,
        winning_proposal__isnull=False,
    ).select_related("winning_proposal__supplier")


def reviews_received_by(supplier):
    return SupplierReview.objects.filter(supplier=supplier).select_related(
        "quote", "quote__institution"
    )


def review_summary(reviews) -> dict:
    """Quantidade, média e data da última avaliação de um conjunto."""

    summary = reviews.aggregate(
        total=Count("pk"), average=Avg("rating"), latest=Max("created_at")
    )
    if summary["average"] is not None:
        summary["average"] = round(summary["average"], 1)
    return summary


def list_proposals_for_membership(membership):
    proposals = Proposal.objects.none()
    if membership:
        organization = membership.organization
        if organization.kind == Organization.Kind.INSTITUTION:
            proposals = Proposal.objects.filter(quote__institution=organization)
        else:
            proposals = Proposal.objects.filter(supplier=organization)
    return (
        proposals.exclude(status=Proposal.Status.SUPERSEDED)
        .select_related("supplier", "quote")
        .order_by("amount", "created_at", "pk")
    )


def get_quote_for_submission(quote_id):
    now = timezone.now()
    return Quote.objects.select_related("institution").get(
        pk=quote_id,
        status=Quote.Status.OPEN,
        opens_at__lte=now,
        closes_at__gt=now,
        institution__is_active=True,
    )


def get_proposal_for_membership(*, proposal_id, membership):
    if membership is None:
        raise Proposal.DoesNotExist
    proposal = Proposal.objects.select_related("quote", "supplier", "submitted_by").get(
        pk=proposal_id
    )
    organization = membership.organization
    if (
        proposal.quote.institution_id != organization.id
        and proposal.supplier_id != organization.id
    ):
        raise Proposal.DoesNotExist
    return proposal


def get_proposal_detail_state(*, proposal, institution=None):
    conversation = Conversation.objects.filter(proposal=proposal).first()
    has_comparable_proposals = bool(
        institution
        and proposal.quote.proposals.filter(
            status__in=[Proposal.Status.ACTIVE, Proposal.Status.SELECTED]
        ).exists()
    )
    is_favorite = bool(
        institution
        and FavoriteSupplier.objects.filter(
            institution=institution,
            supplier=proposal.supplier,
        ).exists()
    )
    return {
        "conversation": conversation,
        "has_comparable_proposals": has_comparable_proposals,
        "is_favorite": is_favorite,
    }


def get_quote_for_comparison(*, quote_id, institution):
    return Quote.objects.get(pk=quote_id, institution=institution)


def list_comparison_proposals(quote):
    return list(
        quote.proposals.filter(
            status__in=[Proposal.Status.ACTIVE, Proposal.Status.SELECTED]
        ).select_related("supplier")
    )


def get_selection_target(*, proposal_id, institution):
    return Proposal.objects.select_related("quote").get(
        pk=proposal_id,
        quote__institution=institution,
    )


def list_completed_quotes_with_reviews(institution):
    quotes = completed_quotes_for(institution)
    reviews = {
        review.quote_id: review
        for review in SupplierReview.objects.filter(quote__in=quotes)
    }
    return quotes, reviews


def get_reviewable_quote(*, quote_id, institution):
    quote = Quote.objects.select_related("winning_proposal__supplier").get(
        pk=quote_id,
        institution=institution,
        status=Quote.Status.CLOSED_WITH_WINNER,
        winning_proposal__isnull=False,
    )
    return quote, SupplierReview.objects.filter(quote=quote).first()
