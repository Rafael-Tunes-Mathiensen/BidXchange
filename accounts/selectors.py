"""Consultas de contas que retornam projeções seguras para a apresentação."""

from __future__ import annotations

from uuid import UUID

from .dtos import (
    ROLE_LABELS,
    PendingInvitationListItemDTO,
    TeamMemberListItemDTO,
)
from .models import OrganizationMembership, TeamInvitation, User


def list_product_accounts():
    return User.objects.filter(is_staff=False, is_superuser=False).order_by(
        "full_name", "email"
    )


def available_memberships_for(user):
    """Consulte os vínculos ativos com suas organizações em ordem estável."""

    return (
        user.organization_memberships.filter(
            is_active=True,
            organization__is_active=True,
        )
        .select_related("organization")
        .order_by("organization__legal_name")
    )


def list_available_memberships(user):
    return list(available_memberships_for(user))


def get_team_page_data(*, user, organization_id, include_email: bool):
    """Agrupe as projeções de leitura usadas na página da equipe."""

    return {
        "organization_memberships": list_available_memberships(user),
        "team_members": list_team_members(
            organization_id=organization_id,
            include_email=include_email,
        ),
        "pending_invitations": list_pending_invitations(
            organization_id=organization_id
        ),
    }


def list_team_members(
    *, organization_id: UUID, include_email: bool
) -> list[TeamMemberListItemDTO]:
    """Retorne somente os campos autorizados da equipe da organização."""

    fields = [
        "id",
        "role",
        "is_active",
        "user__full_name",
        "user__last_login",
    ]
    if include_email:
        fields.append("user__email")

    rows = (
        OrganizationMembership.objects.filter(organization_id=organization_id)
        .order_by("role", "user__full_name", "user__email")
        .values(*fields)
    )
    return [
        TeamMemberListItemDTO(
            id=row["id"],
            display_name=row["user__full_name"] or row.get("user__email", ""),
            email=row.get("user__email"),
            role=row["role"],
            role_label=ROLE_LABELS[row["role"]],
            last_login=row["user__last_login"],
            is_active=row["is_active"],
        )
        for row in rows
    ]


def list_pending_invitations(
    *, organization_id: UUID
) -> list[PendingInvitationListItemDTO]:
    """Retorne convites pendentes sem selecionar ``token_hash``."""

    rows = (
        TeamInvitation.objects.filter(
            organization_id=organization_id,
            accepted_at__isnull=True,
            revoked_at__isnull=True,
        )
        .order_by("-sent_at")
        .values("id", "email", "role", "sent_at", "expires_at")
    )
    return [
        PendingInvitationListItemDTO(
            id=row["id"],
            email=row["email"],
            role_label=ROLE_LABELS[row["role"]],
            sent_at=row["sent_at"],
            expires_at=row["expires_at"],
        )
        for row in rows
    ]
