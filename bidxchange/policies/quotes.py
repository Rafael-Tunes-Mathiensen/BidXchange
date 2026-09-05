"""Políticas de criação e decisão do domínio de cotações."""

from accounts.models import Organization
from accounts.policies import can_decide, can_request


def can_create_quote(membership) -> bool:
    return bool(
        can_request(membership)
        and membership.organization.kind == Organization.Kind.INSTITUTION
    )


def can_manage_quote(membership, quote) -> bool:
    return bool(
        can_request(membership) and quote.institution_id == membership.organization_id
    )


def can_manage_poll(membership, quote) -> bool:
    return bool(
        can_decide(membership) and quote.institution_id == membership.organization_id
    )
