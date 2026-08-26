"""Entrega de e-mails transacionais e emissao de tokens opacos."""

from __future__ import annotations

import hashlib
import secrets
from datetime import timedelta

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.db import transaction
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone

from .dtos import TeamInvitationRequestDTO
from .models import (
    EmailVerificationToken,
    OrganizationEmailVerificationToken,
    TeamInvitation,
)


def digest_token(raw_token: str) -> str:
    """Converta um segredo de alta entropia no valor seguro persistido."""

    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def _new_token() -> str:
    return secrets.token_urlsafe(32)


def send_templated_email(
    *,
    subject: str,
    recipient: str,
    template_name: str,
    context: dict,
) -> int:
    """Envie uma mensagem multipart, mantendo texto simples como alternativa."""

    text_body = render_to_string(
        f"accounts/emails/{template_name}.txt", context
    ).strip()
    html_body = render_to_string(f"accounts/emails/{template_name}.html", context)
    message = EmailMultiAlternatives(
        subject=subject,
        body=text_body,
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=[recipient],
    )
    message.attach_alternative(html_body, "text/html")
    return message.send(fail_silently=False)


def send_email_verification(*, request, user) -> bool:
    """Emita e envie um link de confirmacao, com limite para reenvios."""

    now = timezone.now()
    cooldown = timedelta(
        seconds=getattr(settings, "EMAIL_VERIFICATION_RESEND_COOLDOWN", 60)
    )
    if EmailVerificationToken.objects.filter(
        user=user,
        used_at__isnull=True,
        created_at__gte=now - cooldown,
    ).exists():
        return False

    raw_token = _new_token()
    verification = EmailVerificationToken.objects.create(
        user=user,
        token_hash=digest_token(raw_token),
        expires_at=now
        + timedelta(seconds=getattr(settings, "EMAIL_VERIFICATION_TIMEOUT", 86_400)),
    )
    confirmation_url = request.build_absolute_uri(
        reverse("accounts:email-confirm", kwargs={"token": raw_token})
    )
    try:
        send_templated_email(
            subject="Confirme seu e-mail | BidXchange",
            recipient=user.email,
            template_name="account_verification",
            context={
                "user": user,
                "confirmation_url": confirmation_url,
                "expires_at": verification.expires_at,
            },
        )
    except Exception:
        verification.delete()
        raise
    return True


def send_organization_email_verification(
    *, request, organization, email: str, requested_by
) -> bool:
    """Emita uma confirmacao para trocar o e-mail de contato da organizacao."""

    now = timezone.now()
    cooldown = timedelta(
        seconds=getattr(settings, "EMAIL_VERIFICATION_RESEND_COOLDOWN", 60)
    )
    if OrganizationEmailVerificationToken.objects.filter(
        organization=organization,
        email__iexact=email,
        used_at__isnull=True,
        created_at__gte=now - cooldown,
    ).exists():
        return False

    raw_token = _new_token()
    with transaction.atomic():
        OrganizationEmailVerificationToken.objects.filter(
            organization=organization,
            used_at__isnull=True,
        ).update(used_at=now)
        verification = OrganizationEmailVerificationToken.objects.create(
            organization=organization,
            requested_by=requested_by,
            email=email,
            token_hash=digest_token(raw_token),
            expires_at=now
            + timedelta(
                seconds=getattr(settings, "EMAIL_VERIFICATION_TIMEOUT", 86_400)
            ),
        )

    confirmation_url = request.build_absolute_uri(
        reverse("accounts:organization-email-confirm", kwargs={"token": raw_token})
    )
    try:
        send_templated_email(
            subject="Confirme o novo e-mail da organizacao | BidXchange",
            recipient=email,
            template_name="organization_email_verification",
            context={
                "organization": organization,
                "confirmation_url": confirmation_url,
                "expires_at": verification.expires_at,
            },
        )
    except Exception:
        verification.delete()
        raise
    return True


def send_team_invitation(
    *,
    request,
    organization,
    invitation_request: TeamInvitationRequestDTO,
    invited_by,
) -> TeamInvitation:
    """Crie ou rotacione um convite pendente e envie o novo link."""

    now = timezone.now()
    raw_token = _new_token()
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

    invitation_url = request.build_absolute_uri(
        reverse("accounts:invitation-accept", kwargs={"token": raw_token})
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
