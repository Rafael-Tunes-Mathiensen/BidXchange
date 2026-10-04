"""Consulta e atualização do perfil organizacional."""

from __future__ import annotations

from django.db import transaction

from accounts.address import ADDRESS_FIELDS
from accounts.models import Organization
from bidxchange.services.audit import record_audit

PROFILE_FIELDS = ("legal_name", "trade_name", "phone", "address")


@transaction.atomic
def update_organization_profile(
    *, organization, validated_data: dict, actor, ip_address: str | None = None
):
    current_email = Organization.objects.values_list("email", flat=True).get(
        pk=organization.pk
    )
    requested_email = validated_data["email"]
    email_changed = requested_email.casefold() != current_email.casefold()
    for field in PROFILE_FIELDS:
        setattr(organization, field, validated_data[field])
    for field in ADDRESS_FIELDS:
        if field in validated_data:
            setattr(organization, field, validated_data[field])
    organization.email = current_email if email_changed else requested_email
    organization.save()
    record_audit(
        actor=actor,
        action="organization.updated",
        target_type="accounts.Organization",
        target_id=organization.pk,
        ip_address=ip_address,
    )
    return organization, requested_email if email_changed else None
