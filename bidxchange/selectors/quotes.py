"""Consultas reutilizáveis do domínio de cotações."""

from django.db.models import Avg, Count, Prefetch
from django.utils import timezone

from accounts.models import Organization
from bidxchange.models import (
    AuditEvent,
    FavoriteSupplier,
    InternalPoll,
    PollOption,
    PollParticipant,
    PollVote,
    Proposal,
    Quote,
)
from bidxchange.services.proposals import (
    get_best_eligible_proposal,
    quote_decision_preferences,
)


def favorite_suppliers_for(institution):
    return (
        FavoriteSupplier.objects.filter(institution=institution)
        .select_related("supplier")
        .prefetch_related("supplier__supplier_categories__category")
        .annotate(rating=Avg("supplier__reviews_received__rating"))
    )


def polls_for(institution):
    return (
        InternalPoll.objects.filter(quote__institution=institution)
        .select_related("quote")
        .annotate(participant_count=Count("participants"))
    )


def list_quotes_for_membership(membership):
    """Liste cotações visíveis no espaço organizacional informado."""

    quotes = Quote.objects.none()
    if membership and membership.organization.kind == Organization.Kind.INSTITUTION:
        quotes = Quote.objects.filter(institution=membership.organization)
    elif membership and membership.organization.kind == Organization.Kind.SUPPLIER:
        quotes = Quote.objects.filter(
            status=Quote.Status.OPEN,
            opens_at__lte=timezone.now(),
            closes_at__gt=timezone.now(),
            institution__is_active=True,
        )
    return (
        quotes.select_related("category", "institution")
        .prefetch_related(
            Prefetch(
                "proposals",
                queryset=Proposal.objects.filter(status=Proposal.Status.ACTIVE),
                to_attr="active_proposals",
            )
        )
        .order_by("-created_at", "-pk")
    )


def get_best_eligible_amount(quote):
    """Valor da melhor proposta ativa segundo os critérios salvos na cotação."""

    proposals = getattr(quote, "active_proposals", None)
    if proposals is None:
        proposals = quote.proposals.filter(status=Proposal.Status.ACTIVE)
    best_proposal = get_best_eligible_proposal(
        proposals=proposals,
        preferences=quote_decision_preferences(quote),
    )
    return best_proposal.amount if best_proposal else None


def get_quote_for_membership(*, quote_id, membership):
    """Busque uma cotação somente quando a organização ativa puder consultá-la."""

    if membership is None:
        raise Quote.DoesNotExist
    quote = Quote.objects.select_related(
        "institution", "category", "winning_proposal"
    ).get(pk=quote_id)
    organization = membership.organization
    if organization.kind == Organization.Kind.INSTITUTION:
        if quote.institution_id != organization.id:
            raise Quote.DoesNotExist
    elif not (
        quote.is_accepting_proposals
        or quote.proposals.filter(supplier=organization).exists()
    ):
        raise Quote.DoesNotExist
    return quote


def get_quote_detail_state(*, quote, organization):
    active_proposals = list(quote.proposals.filter(status=Proposal.Status.ACTIVE))
    best_proposal = get_best_eligible_proposal(
        proposals=active_proposals,
        preferences=quote_decision_preferences(quote),
    )
    metrics = {
        "active_proposal_count": len(active_proposals),
        "best_amount": best_proposal.amount if best_proposal else None,
    }
    return {
        **metrics,
        "has_active_proposals": metrics["active_proposal_count"] > 0,
        "current_proposal": next(
            (
                proposal
                for proposal in active_proposals
                if proposal.supplier_id == organization.id
            ),
            None,
        ),
    }


def quote_history_proposals(*, quote, organization):
    proposals = quote.proposals.all()
    if organization.kind == Organization.Kind.SUPPLIER:
        proposals = proposals.filter(supplier=organization)
    return proposals.select_related("supplier").order_by("-created_at", "-pk")


def get_recorded_quote_decision(quote):
    if not quote.winning_proposal_id:
        return None
    return (
        AuditEvent.objects.filter(
            action="proposal.selected",
            target_type="proposals.Proposal",
            target_id=str(quote.winning_proposal_id),
        )
        .select_related("actor")
        .first()
    )


def get_editable_draft_quote(*, quote_id, institution):
    return Quote.objects.get(
        pk=quote_id,
        institution=institution,
        status=Quote.Status.DRAFT,
    )


def get_quote_by_id(quote_id):
    return Quote.objects.get(pk=quote_id)


def get_active_supplier(supplier_id):
    return Organization.objects.get(
        pk=supplier_id,
        kind=Organization.Kind.SUPPLIER,
        is_active=True,
    )


def get_pollable_quote(*, quote_id, institution):
    quote = Quote.objects.get(
        pk=quote_id,
        institution=institution,
        status=Quote.Status.OPEN,
    )
    if not quote.proposals.filter(status=Proposal.Status.ACTIVE).exists():
        raise ValueError("A cotação não possui propostas ativas.")
    return quote


def get_poll_for_membership(*, poll_id, membership):
    poll = InternalPoll.objects.select_related("quote").get(
        pk=poll_id,
        quote__institution=membership.organization,
    )
    participant = PollParticipant.objects.filter(
        poll=poll,
        membership=membership,
    ).first()
    return poll, participant


def get_poll_detail_state(*, poll, participant):
    return {
        "options": poll.options.select_related("proposal__supplier").annotate(
            vote_count=Count("votes")
        ),
        "current_vote": (
            PollVote.objects.filter(participant=participant).first()
            if participant
            else None
        ),
    }


def get_poll_option(*, option_id, poll):
    return PollOption.objects.get(pk=option_id, poll=poll)
