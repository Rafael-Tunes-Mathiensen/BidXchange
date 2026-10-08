"""Políticas de envio e escolha de propostas."""

from accounts.models import Organization
from accounts.policies import can_decide, can_request


def can_submit_proposal(membership) -> bool:
    return bool(
        can_request(membership)
        and membership.organization.kind == Organization.Kind.SUPPLIER
    )


def can_select_proposal(membership, proposal) -> bool:
    return bool(
        can_decide(membership)
        and proposal.quote.institution_id == membership.organization_id
    )


def can_configure_decision_criteria(membership, quote) -> bool:
    return bool(
        (can_request(membership) or can_decide(membership))
        and quote.institution_id == membership.organization_id
    )
