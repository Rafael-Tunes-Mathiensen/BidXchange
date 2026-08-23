"""Politicas de criacao e decisao do dominio de cotacoes."""

from apps.accounts.models import Organization
from apps.accounts.policies import can_decide, can_request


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
