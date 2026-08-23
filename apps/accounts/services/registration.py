"""Cadastro atomico de usuario, organizacao e proprietario."""

from django.db import transaction

from apps.accounts.dtos import OrganizationRegistrationDTO
from apps.accounts.models import Organization, OrganizationMembership
from apps.core.services import record_audit

LEGAL_DOCUMENT_VERSION = "2026-08-23"


@transaction.atomic
def register_organization(
    *,
    user,
    organization_kind,
    registration: OrganizationRegistrationDTO,
    request=None,
):
    """Persista a conta pendente e sua organizacao em uma unica transacao."""

    user.is_active = False
    user.save()
    organization = Organization.objects.create(
        kind=organization_kind,
        legal_name=registration.legal_name,
        trade_name=registration.trade_name,
        cnpj=registration.cnpj,
        email=registration.email,
        phone=registration.phone,
        address=registration.address,
    )
    OrganizationMembership.objects.create(
        organization=organization,
        user=user,
        role=OrganizationMembership.Role.OWNER,
    )
    record_audit(
        actor=user,
        action="account.created",
        target_type="accounts.User",
        target_id=user.pk,
        metadata={
            "organization_kind": organization_kind,
            "legal_acceptance": {
                "accepted": registration.terms_accepted,
                "terms_version": LEGAL_DOCUMENT_VERSION,
                "privacy_version": LEGAL_DOCUMENT_VERSION,
            },
        },
        request=request,
    )
    return user
