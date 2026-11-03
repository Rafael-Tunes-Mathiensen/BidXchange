"""Mutações e comunicações da administração de equipes."""

import uuid

from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.utils import timezone

from accounts.dtos import TeamInvitationRequestDTO
from accounts.emails import send_templated_email
from accounts.models import OrganizationMembership
from accounts.services.invitations import send_team_invitation
from bidxchange.models import Notification
from bidxchange.realtime import revoke_workspace_access
from bidxchange.routing import workspace_reverse
from bidxchange.services.audit import record_audit

ACCESS_CHANGE_MESSAGES = {
    "deactivated": {
        "title": "Acesso à equipe desativado",
        "description": (
            "Seu acesso à equipe {organization} foi desativado. "
            "Fale com o administrador da organização se precisar de ajuda."
        ),
        "email_subject": "Seu acesso à equipe foi desativado | BidXchange",
        "email_heading": "Seu acesso à equipe foi desativado.",
    },
    "reactivated": {
        "title": "Acesso à equipe reativado",
        "description": "Seu acesso à equipe {organization} foi reativado.",
        "email_subject": "Seu acesso à equipe foi reativado | BidXchange",
        "email_heading": "Seu acesso à equipe foi reativado.",
    },
    "removed": {
        "title": "Você foi removido da equipe",
        "description": (
            "Seu acesso à equipe {organization} foi removido. "
            "Sua conta BidXchange permanece ativa."
        ),
        "email_subject": "Você foi removido de uma equipe | BidXchange",
        "email_heading": "Você foi removido da equipe.",
    },
    "role_changed": {
        "title": "Seu cargo na equipe foi atualizado",
        "description": "Seu cargo na equipe {organization} agora é {role}.",
        "email_subject": "Seu cargo na equipe foi atualizado | BidXchange",
        "email_heading": "Seu cargo na equipe foi atualizado.",
    },
}


def _parse_uuid(value, model):
    try:
        return uuid.UUID(str(value))
    except (TypeError, ValueError, AttributeError) as exc:
        raise model.DoesNotExist from exc


def invite_team_member(
    *,
    organization,
    invitation_request: TeamInvitationRequestDTO,
    invited_by,
    site_origin: str,
    ip_address: str | None = None,
):
    invitation = send_team_invitation(
        site_origin=site_origin,
        organization=organization,
        invitation_request=invitation_request,
        invited_by=invited_by,
    )
    record_audit(
        actor=invited_by,
        action="team.invitation_sent",
        target_type="accounts.TeamInvitation",
        target_id=invitation.pk,
        metadata={"organization_id": str(organization.pk)},
        ip_address=ip_address,
    )
    return invitation


def resend_team_invitation(
    *, invitation, invited_by, site_origin: str, ip_address: str | None = None
):
    invitation = send_team_invitation(
        site_origin=site_origin,
        organization=invitation.organization,
        invitation_request=TeamInvitationRequestDTO(
            email=invitation.email,
            role=invitation.role,
        ),
        invited_by=invited_by,
    )
    record_audit(
        actor=invited_by,
        action="team.invitation_resent",
        target_type="accounts.TeamInvitation",
        target_id=invitation.pk,
        ip_address=ip_address,
    )
    return invitation


@transaction.atomic
def cancel_team_invitation(*, invitation, actor, ip_address: str | None = None):
    invitation.revoked_at = timezone.now()
    invitation.save(update_fields=["revoked_at", "updated_at"])
    record_audit(
        actor=actor,
        action="team.invitation_cancelled",
        target_type="accounts.TeamInvitation",
        target_id=invitation.pk,
        ip_address=ip_address,
    )
    return invitation


def _get_mutable_membership(*, membership_id, organization):
    membership = (
        OrganizationMembership.objects.select_for_update()
        .select_related("user", "organization")
        .get(
            id=_parse_uuid(membership_id, OrganizationMembership),
            organization=organization,
        )
    )
    if membership.role == OrganizationMembership.Role.OWNER:
        raise PermissionDenied
    return membership


@transaction.atomic
def change_member_role(
    *, membership_id, organization, role, actor, ip_address: str | None = None
):
    membership = _get_mutable_membership(
        membership_id=membership_id,
        organization=organization,
    )
    membership.role = role
    membership.save(update_fields=["role", "updated_at"])
    record_audit(
        actor=actor,
        action="team.member_role_changed",
        target_type="accounts.OrganizationMembership",
        target_id=membership.pk,
        metadata={"role": membership.role},
        ip_address=ip_address,
    )
    return membership


@transaction.atomic
def set_member_active(
    *,
    membership_id,
    organization,
    is_active: bool,
    actor,
    ip_address: str | None = None,
):
    membership = _get_mutable_membership(
        membership_id=membership_id,
        organization=organization,
    )
    membership.is_active = is_active
    membership.save(update_fields=["is_active", "updated_at"])
    if not is_active:
        revoke_workspace_access(
            user_id=membership.user_id,
            organization_id=membership.organization_id,
        )
    action = "reactivated" if is_active else "deactivated"
    record_audit(
        actor=actor,
        action=f"team.member_{action}",
        target_type="accounts.OrganizationMembership",
        target_id=membership.pk,
        ip_address=ip_address,
    )
    return membership


@transaction.atomic
def remove_team_member(
    *, membership_id, organization, actor, ip_address: str | None = None
):
    membership = _get_mutable_membership(
        membership_id=membership_id,
        organization=organization,
    )
    membership.is_active = False
    membership.save(update_fields=["is_active", "updated_at"])
    revoke_workspace_access(
        user_id=membership.user_id,
        organization_id=membership.organization_id,
    )
    record_audit(
        actor=actor,
        action="team.member_removed",
        target_type="accounts.OrganizationMembership",
        target_id=membership.pk,
        ip_address=ip_address,
    )
    return membership


def notify_team_access_change(*, membership, action: str) -> Notification:
    """Registre e envie um aviso direto sobre uma mudança de acesso."""

    message = ACCESS_CHANGE_MESSAGES[action]
    organization = membership.organization
    description = message["description"].format(
        organization=organization,
        role=membership.get_role_display(),
    )
    with transaction.atomic():
        notification = Notification.objects.create(
            recipient=membership.user,
            title=message["title"],
            description=description,
            kind=f"team.membership_{action}",
            target_url=(
                workspace_reverse(organization, "dashboard")
                if action == "reactivated"
                else ""
            ),
        )
        send_templated_email(
            subject=message["email_subject"],
            recipient=membership.user.email,
            template_name="team_membership_status",
            context={
                "member": membership.user,
                "organization": organization,
                "description": description,
                "heading": message["email_heading"],
            },
        )
    return notification
