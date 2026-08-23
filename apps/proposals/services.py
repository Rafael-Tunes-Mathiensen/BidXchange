"""Workflows transacionais de envio, escolha e avaliacao de propostas."""

from decimal import Decimal

from django.db import transaction
from django.urls import reverse
from django.utils import timezone

from apps.chat.models import Conversation
from apps.core.services import notify_organization, record_audit
from apps.proposals.models import Proposal
from apps.quotes.models import Quote

DECISION_CRITERIA = ("invoice", "price", "delivery")
DEFAULT_DECISION_PREFERENCES = {
    "version": 1,
    "weights": {"invoice": 3, "price": 2, "delivery": 1},
    "required": {"invoice": True, "price": False, "delivery": False},
}


def normalize_decision_preferences(context=None):
    """Valide os critérios enviados pela interface antes de registrar a decisão."""

    if context is None:
        context = DEFAULT_DECISION_PREFERENCES
    if not isinstance(context, dict) or context.get("version", 1) != 1:
        raise ValueError("Os critérios da comparação são inválidos.")
    weights = context.get("weights", {})
    required = context.get("required", {})
    if not isinstance(weights, dict) or not isinstance(required, dict):
        raise ValueError("Os critérios da comparação são inválidos.")

    normalized_weights = {}
    normalized_required = {}
    for criterion in DECISION_CRITERIA:
        weight = weights.get(
            criterion,
            DEFAULT_DECISION_PREFERENCES["weights"][criterion],
        )
        is_required = required.get(
            criterion,
            DEFAULT_DECISION_PREFERENCES["required"][criterion],
        )
        if type(weight) is not int or weight not in {0, 1, 2, 3}:
            raise ValueError("A importância informada para a comparação é inválida.")
        if type(is_required) is not bool:
            raise ValueError(
                "A obrigatoriedade informada para a comparação é inválida."
            )
        normalized_weights[criterion] = weight
        normalized_required[criterion] = bool(is_required and weight > 0)

    return {
        "version": 1,
        "weights": normalized_weights,
        "required": normalized_required,
    }


def build_decision_snapshot(*, proposals, preferences, selected_proposal_id):
    """Recalcule no servidor o ranking anexado ao evento imutável de auditoria."""

    normalized = normalize_decision_preferences(preferences)
    proposals = list(proposals)
    if not proposals:
        raise ValueError("Não há propostas ativas para comparar.")

    minimum_price = min(proposal.amount for proposal in proposals)
    earliest_delivery = min(proposal.delivery_date for proposal in proposals)
    latest_delivery = max(proposal.delivery_date for proposal in proposals)
    delivery_range = (latest_delivery - earliest_delivery).days
    active_criteria = [
        criterion for criterion, weight in normalized["weights"].items() if weight > 0
    ]
    weight_total = sum(normalized["weights"][key] for key in active_criteria)

    ranked = []
    for original_index, proposal in enumerate(proposals):
        scores = {
            "invoice": Decimal("100") if proposal.issues_tax_document else Decimal("0"),
            "price": (minimum_price / proposal.amount) * Decimal("100"),
            "delivery": (
                Decimal("100")
                if delivery_range == 0
                else Decimal("100")
                - (
                    Decimal((proposal.delivery_date - earliest_delivery).days)
                    / Decimal(delivery_range)
                )
                * Decimal("100")
            ),
        }
        meets_required = {
            "invoice": proposal.issues_tax_document,
            "price": proposal.amount == minimum_price,
            "delivery": proposal.delivery_date == earliest_delivery,
        }
        failed_requirements = [
            criterion
            for criterion in active_criteria
            if normalized["required"][criterion] and not meets_required[criterion]
        ]
        contributions = {
            criterion: (
                scores[criterion]
                * Decimal(normalized["weights"][criterion])
                / Decimal(weight_total)
            )
            for criterion in active_criteria
        }
        score = sum(contributions.values(), Decimal("0"))
        ranked.append(
            {
                "proposal": proposal,
                "original_index": original_index,
                "eligible": not failed_requirements,
                "failed_requirements": failed_requirements,
                "score": score,
                "scores": scores,
                "contributions": contributions,
            }
        )

    ranked.sort(
        key=lambda item: (
            not item["eligible"],
            -item["score"],
            item["original_index"],
        )
    )
    eligible_position = 0
    ranking = []
    for item in ranked:
        if item["eligible"]:
            eligible_position += 1
        proposal = item["proposal"]
        ranking.append(
            {
                "proposal_id": str(proposal.pk),
                "supplier_id": str(proposal.supplier_id),
                "supplier": str(proposal.supplier),
                "position": eligible_position if item["eligible"] else None,
                "eligible": item["eligible"],
                "failed_requirements": item["failed_requirements"],
                "score": round(float(item["score"]), 2),
                "criterion_scores": {
                    key: round(float(value), 2)
                    for key, value in item["scores"].items()
                    if key in active_criteria
                },
                "contributions": {
                    key: round(float(value), 2)
                    for key, value in item["contributions"].items()
                },
            }
        )

    selected_id = str(selected_proposal_id)
    selected_entry = next(
        (entry for entry in ranking if entry["proposal_id"] == selected_id),
        None,
    )
    if selected_entry is None:
        raise ValueError("A proposta selecionada não pertence à comparação atual.")

    return {
        "algorithm": "weighted_comparison_v1",
        "criteria": normalized,
        "active_criteria": active_criteria,
        "selected_proposal_id": selected_id,
        "selected_position": selected_entry["position"],
        "selected_score": selected_entry["score"],
        "ranking": ranking,
    }


@transaction.atomic
def submit_proposal(*, proposal, quote, supplier, actor, request=None):
    locked_quote = (
        Quote.objects.select_for_update().select_related("institution").get(pk=quote.pk)
    )
    if not locked_quote.is_accepting_proposals:
        raise ValueError("A cotação não está recebendo propostas.")
    previous = (
        Proposal.objects.select_for_update()
        .filter(
            quote=locked_quote,
            supplier=supplier,
            status=Proposal.Status.ACTIVE,
        )
        .first()
    )
    if previous:
        previous.status = Proposal.Status.SUPERSEDED
        previous.save(update_fields=["status", "updated_at"])
    proposal.quote = locked_quote
    proposal.supplier = supplier
    proposal.submitted_by = actor
    proposal.supersedes = previous
    proposal.status = Proposal.Status.ACTIVE
    proposal.full_clean()
    proposal.save()
    record_audit(
        actor=actor,
        action="proposal.submitted",
        target_type="proposals.Proposal",
        target_id=proposal.pk,
        metadata={"quote_id": str(locked_quote.pk), "replaced": bool(previous)},
        request=request,
    )
    notify_organization(
        locked_quote.institution,
        title="Nova proposta recebida",
        description=f"{supplier} enviou uma oferta para {locked_quote.title}.",
        kind="proposal.submitted",
        target_url=reverse("quotes:detail", kwargs={"quote_id": locked_quote.pk}),
    )
    return proposal, previous


@transaction.atomic
def select_winning_proposal(
    *, proposal_id, institution, actor, decision_context=None, request=None
):
    proposal = (
        Proposal.objects.select_for_update()
        .select_related("quote", "supplier")
        .get(
            pk=proposal_id,
            quote__institution=institution,
            status=Proposal.Status.ACTIVE,
        )
    )
    quote = Quote.objects.select_for_update().get(
        pk=proposal.quote_id,
        status=Quote.Status.OPEN,
    )
    compared_proposals = list(
        Proposal.objects.select_for_update()
        .filter(quote=quote, status=Proposal.Status.ACTIVE)
        .select_related("supplier")
        .order_by("created_at", "pk")
    )
    decision_snapshot = build_decision_snapshot(
        proposals=compared_proposals,
        preferences=decision_context,
        selected_proposal_id=proposal.pk,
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
        defaults={"opened_by": actor},
    )
    record_audit(
        actor=actor,
        action="proposal.selected",
        target_type="proposals.Proposal",
        target_id=proposal.pk,
        metadata={
            "quote_id": str(quote.pk),
            "decision_snapshot": decision_snapshot,
        },
        request=request,
    )
    notify_organization(
        proposal.supplier,
        title="Sua proposta foi selecionada",
        description=f"A proposta para {quote.title} foi escolhida.",
        kind="proposal.selected",
        target_url=reverse("chat:thread", kwargs={"conversation_id": conversation.pk}),
    )
    return proposal, conversation


@transaction.atomic
def save_supplier_review(*, review, quote, actor, request=None):
    review.quote = quote
    review.supplier = quote.winning_proposal.supplier
    review.evaluator = actor
    review.full_clean()
    review.save()
    record_audit(
        actor=actor,
        action="supplier.reviewed",
        target_type="accounts.Organization",
        target_id=review.supplier_id,
        metadata={"quote_id": str(quote.pk), "rating": review.rating},
        request=request,
    )
    return review
