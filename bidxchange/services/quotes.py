"""Workflows transacionais do ciclo de cotações."""

from django.db import transaction
from django.utils import timezone

from bidxchange.models import (
    FavoriteSupplier,
    InternalPoll,
    PollOption,
    PollParticipant,
    PollVote,
    Proposal,
    Quote,
)
from bidxchange.realtime import publish_resource_change
from bidxchange.services.audit import record_audit

QUOTE_INPUT_FIELDS = (
    "title",
    "category",
    "description",
    "quantity",
    "unit",
    "urgency",
    "closes_at",
    "delivery_deadline",
)


def _quote_values(data):
    return {field: data[field] for field in QUOTE_INPUT_FIELDS}


@transaction.atomic
def create_quote(
    *, institution, actor, validated_data, publish: bool, ip_address: str | None = None
):
    quote = Quote(
        **_quote_values(validated_data),
        institution=institution,
        created_by=actor,
        opens_at=timezone.now(),
        status=Quote.Status.OPEN if publish else Quote.Status.DRAFT,
    )
    quote.full_clean()
    quote.save()
    record_audit(
        actor=actor,
        action="quote.created",
        target_type="quotes.Quote",
        target_id=quote.pk,
        metadata={"status": quote.status},
        ip_address=ip_address,
    )
    publish_resource_change(
        resource="quotes",
        action="created",
        message=f"Nova cotação disponível: {quote.title}.",
        organization_id=institution.pk,
        audience_kind="SUPPLIER" if quote.status == Quote.Status.OPEN else "",
    )
    return quote


@transaction.atomic
def update_draft_quote(
    *,
    quote_id,
    institution,
    actor,
    validated_data,
    publish: bool,
    ip_address: str | None = None,
):
    quote = Quote.objects.select_for_update().get(
        pk=quote_id,
        institution=institution,
        status=Quote.Status.DRAFT,
    )
    for field, value in _quote_values(validated_data).items():
        setattr(quote, field, value)
    if publish:
        quote.status = Quote.Status.OPEN
        quote.opens_at = timezone.now()
    quote.full_clean()
    quote.save()
    record_audit(
        actor=actor,
        action="quote.updated",
        target_type="quotes.Quote",
        target_id=quote.pk,
        metadata={"status": quote.status},
        ip_address=ip_address,
    )
    publish_resource_change(
        resource="quotes",
        action="updated",
        message=f"A cotação {quote.title} foi atualizada.",
        organization_id=institution.pk,
        audience_kind="SUPPLIER" if quote.status == Quote.Status.OPEN else "",
    )
    return quote


@transaction.atomic
def close_quote(*, quote_id, institution, actor, ip_address: str | None = None):
    quote = Quote.objects.select_for_update().get(
        pk=quote_id,
        institution=institution,
        status__in=[Quote.Status.DRAFT, Quote.Status.OPEN],
    )
    quote.status = (
        Quote.Status.CANCELLED
        if quote.status == Quote.Status.DRAFT
        else Quote.Status.CLOSED_WITHOUT_WINNER
    )
    quote.closed_at = timezone.now()
    quote.save(update_fields=["status", "closed_at", "updated_at"])
    record_audit(
        actor=actor,
        action="quote.closed",
        target_type="quotes.Quote",
        target_id=quote.pk,
        metadata={"status": quote.status},
        ip_address=ip_address,
    )
    publish_resource_change(
        resource="quotes",
        action="closed",
        message=f"A cotação {quote.title} foi encerrada.",
        organization_id=institution.pk,
        audience_kind=(
            "SUPPLIER" if quote.status == Quote.Status.CLOSED_WITHOUT_WINNER else ""
        ),
    )
    return quote


@transaction.atomic
def toggle_favorite(
    *, institution, supplier, actor, ip_address: str | None = None
) -> bool:
    favorite, created = FavoriteSupplier.objects.get_or_create(
        institution=institution,
        supplier=supplier,
        defaults={"created_by": actor},
    )
    if not created:
        favorite.delete()
    record_audit(
        actor=actor,
        action=("supplier.favorite_added" if created else "supplier.favorite_removed"),
        target_type="accounts.Organization",
        target_id=supplier.pk,
        ip_address=ip_address,
    )
    return created


@transaction.atomic
def remove_favorite(
    *, institution, supplier_id, actor, ip_address: str | None = None
) -> bool:
    """Remova um favorito; retorne False quando ele já não existir."""

    deleted, _ = FavoriteSupplier.objects.filter(
        institution=institution,
        supplier_id=supplier_id,
    ).delete()
    if not deleted:
        return False
    record_audit(
        actor=actor,
        action="supplier.favorite_removed",
        target_type="accounts.Organization",
        target_id=supplier_id,
        ip_address=ip_address,
    )
    return True


@transaction.atomic
def create_poll(
    *, validated_data, quote, participants, actor, ip_address: str | None = None
):
    poll = InternalPoll(
        title=validated_data["title"],
        description=validated_data["description"],
        closes_at=validated_data["closes_at"],
    )
    poll.quote = quote
    poll.created_by = actor
    poll.status = InternalPoll.Status.OPEN
    poll.full_clean()
    poll.save()
    proposals = quote.proposals.filter(status=Proposal.Status.ACTIVE).select_related(
        "supplier"
    )
    PollOption.objects.bulk_create(
        [
            PollOption(
                poll=poll,
                label=(f"{proposal.supplier} · CNPJ {proposal.supplier.cnpj}"),
                proposal=proposal,
            )
            for proposal in proposals
        ]
    )
    PollParticipant.objects.bulk_create(
        [
            PollParticipant(poll=poll, membership=membership)
            for membership in participants
        ]
    )
    record_audit(
        actor=actor,
        action="poll.created",
        target_type="quotes.InternalPoll",
        target_id=poll.pk,
        metadata={"quote_id": str(quote.pk)},
        ip_address=ip_address,
    )
    return poll


@transaction.atomic
def cast_poll_vote(*, poll, participant, option, actor, ip_address: str | None = None):
    vote, _ = PollVote.objects.update_or_create(
        participant=participant,
        defaults={"option": option},
    )
    record_audit(
        actor=actor,
        action="poll.voted",
        target_type="quotes.InternalPoll",
        target_id=poll.pk,
        ip_address=ip_address,
    )
    return vote
