"""Consulta e aceite transacional de convites de equipe."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from urllib.parse import urljoin

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.urls import reverse
from django.utils import timezone

from accounts.dtos import TeamInvitationRequestDTO
from accounts.emails import send_templated_email
from accounts.models import OrganizationMembership, TeamInvitation
from accounts.services.tokens import digest_token, new_token
from bidxchange.services.audit import record_audit


@dataclass(frozen=True, slots=True)
class InvitationAcceptance:
    invitation: TeamInvitation
    user: object
    created_user: bool


def _absolute_url(site_origin: str, path: str) -> str:
    return urljoin(f"{site_origin.rstrip('/')}/", path.lstrip("/"))


def send_team_invitation(
    *,
    site_origin: str,
    organization,
    invitation_request: TeamInvitationRequestDTO,
    invited_by,
) -> TeamInvitation:
    """Crie ou rotacione um convite pendente e envie o novo link."""

    now = timezone.now()
    raw_token = new_token()
    normalized_email = invitation_request.email
    with transaction.atomic():
        invitation = (
            TeamInvitation.objects.select_for_update()
            .filter(
                organization=organization,
                email__iexact=normalized_email,
                accepted_at__isnull=True,
                revoked_at__isnull=True,
            )
            .first()
        )
        values = {
            "email": normalized_email,
            "role": invitation_request.role,
            "invited_by": invited_by,
            "token_hash": digest_token(raw_token),
            "expires_at": now
            + timedelta(seconds=getattr(settings, "TEAM_INVITATION_TIMEOUT", 604_800)),
            "sent_at": now,
        }
        if invitation:
            for field, value in values.items():
                setattr(invitation, field, value)
            invitation.save(update_fields=[*values, "updated_at"])
        else:
            invitation = TeamInvitation.objects.create(
                organization=organization,
                **values,
            )

        # A mensagem entra na fila junto com a rotação do token: ou ambos
        # persistem ou nenhum, e uma falha de SMTP não invalida o novo link.
        invitation_url = _absolute_url(
            site_origin,
            reverse("accounts:invitation-accept", kwargs={"token": raw_token}),
        )
        send_templated_email(
            subject=f"Convite para a equipe {organization} | BidXchange",
            recipient=normalized_email,
            template_name="team_invitation",
            context={
                "invitation": invitation,
                "invitation_url": invitation_url,
                "invited_by": invited_by,
                "organization": organization,
            },
        )
    return invitation


def get_team_invitation(raw_token: str, *, lock: bool = False):
    queryset = TeamInvitation.objects.select_related("organization", "invited_by")
    if lock:
        queryset = queryset.select_for_update(of=("self",))
    return queryset.filter(token_hash=digest_token(raw_token)).first()


def team_invitation_is_valid(invitation) -> bool:
    return bool(
        invitation
        and invitation.accepted_at is None
        and invitation.revoked_at is None
        and invitation.expires_at > timezone.now()
    )


def find_user_by_email(email: str):
    return get_user_model().objects.filter(email__iexact=email).first()


@transaction.atomic
def accept_team_invitation(
    *,
    raw_token: str,
    authenticated_user,
    new_user_data: dict | None = None,
    ip_address: str | None = None,
) -> InvitationAcceptance | None:
    """Aceite o convite com autorização revalidada na transação.

    Para criar uma conta, ``new_user_data`` deve ser ``cleaned_data`` de
    InvitationSignupForm válido, incluindo a senha já validada.
    """

    invitation = get_team_invitation(raw_token, lock=True)
    if not team_invitation_is_valid(invitation):
        return None

    user = find_user_by_email(invitation.email)
    created_user = user is None
    if created_user:
        if new_user_data is None:
            raise ValueError("Os dados da nova conta não foram informados.")
        user = get_user_model()(
            email=invitation.email,
            full_name=new_user_data["full_name"],
        )
        user.set_password(new_user_data["password1"])
        user.is_active = True
        user.email_verified_at = timezone.now()
        user.save()
    elif (
        authenticated_user is None
        or authenticated_user.pk != user.pk
        or not user.is_active
    ):
        raise PermissionDenied
    elif user.email_verified_at is None:
        user.email_verified_at = timezone.now()
        user.save(update_fields=["email_verified_at"])

    membership, _ = OrganizationMembership.objects.get_or_create(
        organization=invitation.organization,
        user=user,
        defaults={"role": invitation.role, "is_active": True},
    )
    if membership.role != OrganizationMembership.Role.OWNER:
        membership.role = invitation.role
        membership.is_active = True
        membership.save(update_fields=["role", "is_active", "updated_at"])

    invitation.accepted_by = user
    invitation.accepted_at = timezone.now()
    invitation.save(update_fields=["accepted_by", "accepted_at", "updated_at"])
    record_audit(
        actor=user,
        action=(
            "account.created_from_invitation"
            if created_user
            else "team.invitation_accepted"
        ),
        target_type="accounts.Organization",
        target_id=invitation.organization_id,
        metadata={"invitation_id": str(invitation.pk)},
        ip_address=ip_address,
    )
    return InvitationAcceptance(
        invitation=invitation,
        user=user,
        created_user=created_user,
    )
