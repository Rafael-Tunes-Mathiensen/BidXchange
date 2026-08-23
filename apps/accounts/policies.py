"""Politicas de autorizacao baseadas na associacao organizacional ativa."""

from apps.accounts.models import OrganizationMembership

MANAGEMENT_ROLES = {
    OrganizationMembership.Role.OWNER,
    OrganizationMembership.Role.REQUESTER,
}
DECISION_ROLES = {
    OrganizationMembership.Role.OWNER,
    OrganizationMembership.Role.APPROVER,
}


def can_manage_team(membership) -> bool:
    return bool(membership and membership.role == OrganizationMembership.Role.OWNER)


def can_request(membership) -> bool:
    return bool(membership and membership.role in MANAGEMENT_ROLES)


def can_decide(membership) -> bool:
    return bool(membership and membership.role in DECISION_ROLES)
