"""Convites enviados por instituições para fornecedores se cadastrarem."""

from __future__ import annotations

from datetime import timedelta
from urllib.parse import urljoin

from django.conf import settings
from django.db import transaction
from django.urls import reverse
from django.utils import timezone

from accounts.emails import send_templated_email
from accounts.models import SupplierInvitation
from accounts.services.authentication import _consume_attempt
from accounts.services.tokens import digest_token, new_token
from bidxchange.services.audit import record_audit

INVALID = "invalid"
EXPIRED = "expired"
USED = "used"
VALID = "valid"


class SupplierInvitationRateLimited(Exception):
    """A organização excedeu o limite de convites na janela configurada."""


def _absolute_url(site_origin: str, path: str) -> str:
    return urljoin(f"{site_origin.rstrip('/')}/", path.lstrip("/"))


def consume_supplier_invitation_attempt(organization) -> bool:
    """Reserve um envio; True indica que o limite foi atingido."""

    return _consume_attempt(
        f"supplier-invitation-rate:{organization.pk}",
        settings.SUPPLIER_INVITATION_RATE_LIMIT,
        settings.SUPPLIER_INVITATION_RATE_WINDOW,
    )


def send_supplier_invitation(
    *,
    site_origin: str,
    organization,
    email: str,
    invited_by,
    ip_address: str | None = None,
) -> SupplierInvitation:
    """Crie ou rotacione o convite pendente e enfileire o novo link."""

    if consume_supplier_invitation_attempt(organization):
        raise SupplierInvitationRateLimited

    now = timezone.now()
    raw_token = new_token()
    normalized_email = email.strip().lower()
    with transaction.atomic():
        invitation = (
            SupplierInvitation.objects.select_for_update()
            .filter(
                organization=organization,
                email__iexact=normalized_email,
                accepted_at__isnull=True,
            )
            .first()
        )
        values = {
            "email": normalized_email,
            "invited_by": invited_by,
            "token_hash": digest_token(raw_token),
            "expires_at": now + timedelta(seconds=settings.SUPPLIER_INVITATION_TIMEOUT),
            "sent_at": now,
        }
        resent = invitation is not None
        if invitation:
            for field, value in values.items():
                setattr(invitation, field, value)
            invitation.save(update_fields=[*values, "updated_at"])
        else:
            invitation = SupplierInvitation.objects.create(
                organization=organization, **values
            )

        invitation_url = _absolute_url(
            site_origin,
            reverse("accounts:supplier-invitation-accept", kwargs={"token": raw_token}),
        )
        send_templated_email(
            subject=f"{organization} convidou você para o BidXchange",
            recipient=normalized_email,
            template_name="supplier_invitation",
            context={
                "invitation": invitation,
                "invitation_url": invitation_url,
                "invited_by": invited_by,
                "organization": organization,
            },
        )
        record_audit(
            actor=invited_by,
            action=(
                "supplier.invitation_resent" if resent else "supplier.invitation_sent"
            ),
            target_type="accounts.SupplierInvitation",
            target_id=invitation.pk,
            metadata={"organization_id": str(organization.pk)},
            ip_address=ip_address,
        )
    return invitation


def get_supplier_invitation(raw_token: str, *, lock: bool = False):
    if not raw_token:
        return None
    queryset = SupplierInvitation.objects.select_related("organization")
    if lock:
        queryset = queryset.select_for_update(of=("self",))
    return queryset.filter(token_hash=digest_token(raw_token)).first()


def supplier_invitation_status(invitation) -> str:
    if invitation is None:
        return INVALID
    if invitation.accepted_at is not None:
        return USED
    if invitation.expires_at <= timezone.now():
        return EXPIRED
    return VALID


def accept_supplier_invitation(
    *, raw_token: str, user, ip_address: str | None = None
) -> SupplierInvitation | None:
    """Marque o convite como usado pelo cadastro recém-criado.

    Deve rodar na transação do cadastro; convites inválidos são ignorados para
    não impedir um cadastro legítimo.
    """

    invitation = get_supplier_invitation(raw_token, lock=True)
    if supplier_invitation_status(invitation) != VALID:
        return None
    invitation.accepted_by = user
    invitation.accepted_at = timezone.now()
    invitation.save(update_fields=["accepted_by", "accepted_at", "updated_at"])
    record_audit(
        actor=user,
        action="supplier.invitation_accepted",
        target_type="accounts.SupplierInvitation",
        target_id=invitation.pk,
        metadata={
            "organization_id": str(invitation.organization_id),
            "email_matches": invitation.email == user.email.lower(),
        },
        ip_address=ip_address,
    )
    return invitation
