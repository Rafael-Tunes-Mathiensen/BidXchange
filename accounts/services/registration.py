"""Cadastro atômico de usuário, organização e proprietário."""

from django.contrib.auth import get_user_model
from django.db import transaction

from accounts.address import ADDRESS_FIELDS
from accounts.dtos import OrganizationRegistrationDTO
from accounts.models import Organization, OrganizationMembership
from accounts.services.supplier_invitations import accept_supplier_invitation
from bidxchange.services.audit import record_audit
from bidxchange.services.profile import replace_supplier_categories

TERMS_DOCUMENT_VERSION = "2026-08-23"
PRIVACY_DOCUMENT_VERSION = "2026-11-26"


@transaction.atomic
def register_organization(
    *,
    user_data: dict,
    organization_kind,
    registration: OrganizationRegistrationDTO,
    ip_address: str | None = None,
    supplier_invitation_token: str | None = None,
):
    """Persista a conta pendente e sua organização em uma única transação.

    ``user_data`` deve ser ``cleaned_data`` de OrganizationSignupForm válido;
    o formulário valida a senha, a normalização e o aceite dos documentos.
    """

    user = get_user_model()(
        email=user_data["email"],
        full_name=user_data["full_name"],
    )
    user.set_password(user_data["password1"])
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
        other_supplier_category=registration.other_supplier_category,
        **{name: getattr(registration, name) for name in ADDRESS_FIELDS},
    )
    if organization_kind == Organization.Kind.SUPPLIER:
        replace_supplier_categories(
            organization=organization,
            category_ids=registration.supplier_category_ids,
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
                "terms_version": TERMS_DOCUMENT_VERSION,
                "privacy_version": PRIVACY_DOCUMENT_VERSION,
            },
        },
        ip_address=ip_address,
    )
    if supplier_invitation_token and organization_kind == Organization.Kind.SUPPLIER:
        accept_supplier_invitation(
            raw_token=supplier_invitation_token,
            user=user,
            ip_address=ip_address,
        )
    return user
