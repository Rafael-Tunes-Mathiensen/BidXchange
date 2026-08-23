"""Consultas de contas que retornam projeções seguras para a apresentação."""

from __future__ import annotations

from uuid import UUID

from .dtos import (
    ROLE_LABELS,
    PendingInvitationListItemDTO,
    TeamMemberListItemDTO,
)
from .models import OrganizationMembership, TeamInvitation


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
