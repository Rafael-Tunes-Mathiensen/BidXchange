"""Emissão e consumo transacional de confirmações de e-mail."""

from __future__ import annotations

from datetime import timedelta
from urllib.parse import urljoin

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction
from django.urls import reverse
from django.utils import timezone

from accounts.emails import send_templated_email
from accounts.models import (
    EmailVerificationToken,
    Organization,
    OrganizationEmailVerificationToken,
    OrganizationMembership,
)
from accounts.services.tokens import digest_token, new_token
from bidxchange.services.audit import record_audit


def _absolute_url(site_origin: str, path: str) -> str:
    return urljoin(f"{site_origin.rstrip('/')}/", path.lstrip("/"))


def find_pending_user_by_email(email: str):
    return (
        get_user_model()
        .objects.filter(
            email__iexact=email,
            is_active=False,
            email_verified_at__isnull=True,
        )
        .first()
    )


def send_account_email_verification(*, user, site_origin: str) -> bool:
    """Emita um link somente para um cadastro que ainda aguarda confirmação."""

    now = timezone.now()
    with transaction.atomic():
        user = get_user_model().objects.select_for_update().filter(pk=user.pk).first()
        if user is None:
            return False
        if user.is_active or user.email_verified_at is not None:
            if not user.is_active and user.email_verified_at is not None:
                EmailVerificationToken.objects.filter(
                    user=user,
                    used_at__isnull=True,
                ).update(used_at=now)
            return False

        cooldown = timedelta(
            seconds=getattr(settings, "EMAIL_VERIFICATION_RESEND_COOLDOWN", 60)
        )
        if EmailVerificationToken.objects.filter(
            user=user,
            used_at__isnull=True,
            created_at__gte=now - cooldown,
        ).exists():
            return False

        raw_token = new_token()
        verification = EmailVerificationToken.objects.create(
            user=user,
            token_hash=digest_token(raw_token),
            expires_at=now
            + timedelta(
                seconds=getattr(settings, "EMAIL_VERIFICATION_TIMEOUT", 86_400)
            ),
        )
    confirmation_url = _absolute_url(
        site_origin,
        reverse("accounts:email-confirm", kwargs={"token": raw_token}),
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


def get_account_email_verification(raw_token: str, *, lock: bool = False):
    queryset = EmailVerificationToken.objects.select_related("user")
    if lock:
        queryset = queryset.select_for_update()
    return queryset.filter(token_hash=digest_token(raw_token)).first()


def account_email_verification_is_valid(verification) -> bool:
    return bool(
        verification
        and verification.used_at is None
        and verification.expires_at > timezone.now()
        and not verification.user.is_active
        and verification.user.email_verified_at is None
    )


@transaction.atomic
def confirm_account_email(*, raw_token: str, ip_address: str | None = None):
    verification = get_account_email_verification(raw_token, lock=True)
    if verification is None:
        return None

    now = timezone.now()
    user = get_user_model().objects.select_for_update().get(pk=verification.user_id)
    verification.user = user
    if not account_email_verification_is_valid(verification):
        if not user.is_active and user.email_verified_at is not None:
            EmailVerificationToken.objects.filter(
                user=user,
                used_at__isnull=True,
            ).update(used_at=now)
        return None

    user.is_active = True
    user.email_verified_at = now
    user.save(update_fields=["is_active", "email_verified_at"])
    Organization.objects.filter(
        memberships__user=user,
        memberships__role=OrganizationMembership.Role.OWNER,
        memberships__is_active=True,
        email__iexact=user.email,
    ).update(is_verified=True)
    EmailVerificationToken.objects.filter(
        user=user,
        used_at__isnull=True,
    ).update(used_at=now)
    record_audit(
        actor=user,
        action="account.email_verified",
        target_type="accounts.User",
        target_id=user.pk,
        ip_address=ip_address,
    )
    return user


def send_organization_email_verification(
    *, organization, email: str, requested_by, site_origin: str
) -> bool:
    """Emita uma confirmação para trocar o e-mail da organização."""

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

    raw_token = new_token()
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

    confirmation_url = _absolute_url(
        site_origin,
        reverse("accounts:organization-email-confirm", kwargs={"token": raw_token}),
    )
    try:
        send_templated_email(
            subject="Confirme o novo e-mail da organização | BidXchange",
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


def get_organization_email_verification(raw_token: str, *, lock: bool = False):
    queryset = OrganizationEmailVerificationToken.objects.select_related(
        "organization", "requested_by"
    )
    if lock:
        queryset = queryset.select_for_update(of=("self",))
    return queryset.filter(token_hash=digest_token(raw_token)).first()


def organization_email_verification_is_valid(verification) -> bool:
    return bool(
        verification
        and verification.used_at is None
        and verification.expires_at > timezone.now()
    )


@transaction.atomic
def confirm_organization_email(*, raw_token: str, ip_address: str | None = None):
    verification = get_organization_email_verification(raw_token, lock=True)
    if not organization_email_verification_is_valid(verification):
        return None

    now = timezone.now()
    organization = verification.organization
    organization.email = verification.email
    organization.is_verified = True
    organization.save(update_fields=["email", "is_verified", "updated_at"])
    OrganizationEmailVerificationToken.objects.filter(
        organization=organization,
        used_at__isnull=True,
    ).update(used_at=now)
    record_audit(
        actor=verification.requested_by,
        action="organization.email_verified",
        target_type="accounts.Organization",
        target_id=organization.pk,
        metadata={"email": organization.email},
        ip_address=ip_address,
    )
    return organization
