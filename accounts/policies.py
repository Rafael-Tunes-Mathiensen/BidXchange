"""Políticas de autorização baseadas na associação organizacional ativa."""

from accounts.models import OrganizationMembership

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


def can_manage_accounts(user) -> bool:
    return user.is_active and user.is_staff and user.has_perm("accounts.change_user")


def can_request(membership) -> bool:
    return bool(membership and membership.role in MANAGEMENT_ROLES)


def can_decide(membership) -> bool:
    return bool(membership and membership.role in DECISION_ROLES)
