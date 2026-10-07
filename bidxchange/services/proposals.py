"""Workflows transacionais de envio, escolha e avaliação de propostas."""

from datetime import date
from decimal import Decimal, InvalidOperation

from django.db import transaction
from django.utils import timezone

from bidxchange.models import (
    Conversation,
    Proposal,
    Quote,
    SupplierReview,
)
from bidxchange.routing import workspace_reverse
from bidxchange.services.audit import record_audit
from bidxchange.services.notifications import notify_organization

DECISION_CRITERIA = ("invoice", "price", "delivery")
DEFAULT_DECISION_PREFERENCES = {
    "version": 2,
    "weights": {"invoice": 3, "price": 2, "delivery": 1},
    "constraints": {
        "invoice_required": True,
        "max_amount": None,
        "delivery_by": None,
    },
}


def normalize_decision_preferences(context=None):
    """Valide os critérios enviados pela interface antes de registrar a decisão."""

    if context is None:
        context = DEFAULT_DECISION_PREFERENCES
    if not isinstance(context, dict) or context.get("version") != 2:
        raise ValueError("Os critérios da comparação são inválidos.")
    weights = context.get("weights", {})
    constraints = context.get("constraints", {})
    if not isinstance(weights, dict) or not isinstance(constraints, dict):
        raise ValueError("Os critérios da comparação são inválidos.")

    normalized_weights = {}
    for criterion in DECISION_CRITERIA:
        weight = weights.get(
            criterion,
            DEFAULT_DECISION_PREFERENCES["weights"][criterion],
        )
        if type(weight) is not int or weight not in {0, 1, 2, 3}:
            raise ValueError("A importância informada para a comparação é inválida.")
        normalized_weights[criterion] = weight

    invoice_required = constraints.get(
        "invoice_required",
        DEFAULT_DECISION_PREFERENCES["constraints"]["invoice_required"],
    )
    if type(invoice_required) is not bool:
        raise ValueError("A exigência de nota fiscal é inválida.")

    raw_max_amount = constraints.get("max_amount")
    if raw_max_amount in (None, ""):
        max_amount = None
    else:
        if isinstance(raw_max_amount, bool):
            raise ValueError("O valor máximo informado é inválido.")
        try:
            max_amount_value = Decimal(str(raw_max_amount))
        except (InvalidOperation, ValueError):
            raise ValueError("O valor máximo informado é inválido.") from None
        if (
            not max_amount_value.is_finite()
            or max_amount_value <= 0
            or max_amount_value > Decimal("999999999999.99")
        ):
            raise ValueError("O valor máximo informado é inválido.")
        max_amount = format(max_amount_value.quantize(Decimal("0.01")), "f")

    raw_delivery_by = constraints.get("delivery_by")
    if raw_delivery_by in (None, ""):
        delivery_by = None
    elif not isinstance(raw_delivery_by, str):
        raise ValueError("A data limite de entrega é inválida.")
    else:
        try:
            delivery_by = date.fromisoformat(raw_delivery_by).isoformat()
        except ValueError:
            raise ValueError("A data limite de entrega é inválida.") from None

    return {
        "version": 2,
        "weights": normalized_weights,
        "constraints": {
            "invoice_required": invoice_required,
            "max_amount": max_amount,
            "delivery_by": delivery_by,
        },
    }


def quote_decision_preferences(quote):
    """Retorne os critérios salvos na cotação ou os sugeridos quando ausentes."""

    try:
        return normalize_decision_preferences(quote.decision_preferences)
    except ValueError:
        return normalize_decision_preferences()


@transaction.atomic
def save_quote_decision_preferences(
    *, quote_id, institution, actor, preferences, ip_address: str | None = None
):
    """Persista os critérios da instituição usados em todas as telas da cotação."""

    quote = Quote.objects.select_for_update(of=("self",)).get(
        pk=quote_id,
        institution=institution,
    )
    if quote.status != Quote.Status.OPEN:
        raise ValueError("Os critérios só podem ser alterados em cotações abertas.")
    normalized = normalize_decision_preferences(preferences)
    if quote.decision_preferences != normalized:
        quote.decision_preferences = normalized
        quote.save(update_fields=["decision_preferences", "updated_at"])
        record_audit(
            actor=actor,
            action="quote.decision_criteria_updated",
            target_type="quotes.Quote",
            target_id=quote.pk,
            metadata={"criteria": normalized},
            ip_address=ip_address,
        )
    return quote


def rank_proposals_for_decision(*, proposals, preferences=None):
    """Retorne o ranking completo considerando elegibilidade e pesos do comparador."""

    normalized = normalize_decision_preferences(preferences)
    proposal_list = list(proposals)
    if not proposal_list:
        return []

    minimum_price = min(proposal.amount for proposal in proposal_list)
    earliest_delivery = min(proposal.delivery_date for proposal in proposal_list)
    latest_delivery = max(proposal.delivery_date for proposal in proposal_list)
    delivery_range = (latest_delivery - earliest_delivery).days
    active_criteria = [
        criterion for criterion, weight in normalized["weights"].items() if weight > 0
    ]
    weight_total = sum(normalized["weights"][key] for key in active_criteria)

    ranked = []
    for original_index, proposal in enumerate(proposal_list):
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
        failed_requirements = []
        constraints = normalized["constraints"]
        if constraints["invoice_required"] and not proposal.issues_tax_document:
            failed_requirements.append("invoice")
        if constraints["max_amount"] is not None and proposal.amount > Decimal(
            constraints["max_amount"]
        ):
            failed_requirements.append("price_limit")
        if constraints[
            "delivery_by"
        ] is not None and proposal.delivery_date > date.fromisoformat(
            constraints["delivery_by"]
        ):
            failed_requirements.append("delivery_limit")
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
    return ranked


def get_best_eligible_proposal(*, proposals, preferences=None):
    """Retorne a proposta melhor conforme os mesmos critérios da comparação."""

    for item in rank_proposals_for_decision(
        proposals=proposals, preferences=preferences
    ):
        if item["eligible"]:
            return item["proposal"]
    return None


def build_decision_snapshot(*, proposals, preferences, selected_proposal_id):
    """Recalcule no servidor o ranking anexado ao evento imutável de auditoria."""

    ranked = rank_proposals_for_decision(proposals=proposals, preferences=preferences)
    if not ranked:
        raise ValueError("Não há propostas ativas para comparar.")

    normalized = normalize_decision_preferences(preferences)
    active_criteria = [
        criterion for criterion, weight in normalized["weights"].items() if weight > 0
    ]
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
        "algorithm": "weighted_comparison_v2",
        "scope": "quote_criteria",
        "criteria": normalized,
        "active_criteria": active_criteria,
        "selected_proposal_id": selected_id,
        "selected_position": selected_entry["position"],
        "selected_score": selected_entry["score"],
        "ranking": ranking,
    }


@transaction.atomic
def submit_proposal(
    *, validated_data, quote, supplier, actor, ip_address: str | None = None
):
    locked_quote = (
        Quote.objects.select_related("institution")
        .select_for_update(of=("self",))
        .get(pk=quote.pk)
    )
    if not locked_quote.is_accepting_proposals:
        raise ValueError("A cotação não está recebendo propostas.")
    previous = (
        Proposal.objects.select_for_update(of=("self",))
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
    proposal = Proposal(
        amount=validated_data["amount"],
        delivery_date=validated_data["delivery_date"],
        payment_terms=validated_data["payment_terms"],
        brand=validated_data["brand"],
        notes=validated_data["notes"],
        issues_tax_document=validated_data["issues_tax_document"],
    )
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
        ip_address=ip_address,
    )
    notify_organization(
        locked_quote.institution,
        title="Nova proposta recebida",
        description=f"{supplier} enviou uma oferta para {locked_quote.title}.",
        kind="proposal.submitted",
        target_url=workspace_reverse(
            locked_quote.institution,
            "quote-detail",
            kwargs={"quote_id": locked_quote.pk},
        ),
    )
    return proposal, previous


@transaction.atomic
def select_winning_proposal(
    *,
    proposal_id,
    institution,
    actor,
    decision_context=None,
    ip_address: str | None = None,
):
    # A leitura inicial só localiza a cotação. O estado da proposta é confirmado
    # depois de bloquear a cotação, na mesma ordem usada pelo envio de propostas.
    quote_id = (
        Proposal.objects.filter(
            quote__institution=institution,
            status=Proposal.Status.ACTIVE,
        )
        .values_list("quote_id", flat=True)
        .get(pk=proposal_id)
    )
    quote = Quote.objects.select_for_update(of=("self",)).get(
        pk=quote_id,
        institution=institution,
        status=Quote.Status.OPEN,
    )
    compared_proposals = list(
        Proposal.objects.select_for_update(of=("self",))
        .filter(quote=quote, status=Proposal.Status.ACTIVE)
        .select_related("supplier")
        .order_by("pk")
    )
    proposal = next(
        (
            candidate
            for candidate in compared_proposals
            if str(candidate.pk) == str(proposal_id)
        ),
        None,
    )
    if proposal is None:
        raise Proposal.DoesNotExist("A proposta não está ativa nesta cotação.")
    compared_proposals.sort(key=lambda candidate: (candidate.created_at, candidate.pk))
    if decision_context is None:
        preferences = quote_decision_preferences(quote)
    else:
        preferences = normalize_decision_preferences(decision_context)
    decision_snapshot = build_decision_snapshot(
        proposals=compared_proposals,
        preferences=preferences,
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
    quote.decision_preferences = preferences
    quote.save(
        update_fields=[
            "decision_preferences",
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
        ip_address=ip_address,
    )
    notify_organization(
        proposal.supplier,
        title="Sua proposta foi selecionada",
        description=f"A proposta para {quote.title} foi escolhida.",
        kind="proposal.selected",
        target_url=workspace_reverse(
            proposal.supplier,
            "chat-thread",
            kwargs={"conversation_id": conversation.pk},
        ),
    )
    return proposal, conversation


@transaction.atomic
def save_supplier_review(
    *,
    validated_data,
    quote,
    actor,
    review=None,
    ip_address: str | None = None,
):
    if review is None:
        review = SupplierReview()
    review.rating = validated_data["rating"]
    review.comment = validated_data["comment"]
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
        ip_address=ip_address,
    )
    return review
