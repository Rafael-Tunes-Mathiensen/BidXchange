"""Consulta e atualização do perfil organizacional."""

from __future__ import annotations

from django.db import transaction

from accounts.address import ADDRESS_FIELDS
from accounts.models import Organization
from bidxchange.models import SupplierCategory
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
    if "supplier_categories" in validated_data:
        organization.other_supplier_category = validated_data["other_supplier_category"]
        replace_supplier_categories(
            organization=organization,
            category_ids=[
                category.pk for category in validated_data["supplier_categories"]
            ],
        )
    organization.save()
    record_audit(
        actor=actor,
        action="organization.updated",
        target_type="accounts.Organization",
        target_id=organization.pk,
        ip_address=ip_address,
    )
    return organization, requested_email if email_changed else None


def replace_supplier_categories(*, organization, category_ids) -> None:
    """Sincronize as categorias do fornecedor, preservando vínculos mantidos."""

    category_ids = set(category_ids)
    links = SupplierCategory.objects.filter(supplier=organization)
    links.exclude(category_id__in=category_ids).delete()
    existing = set(links.values_list("category_id", flat=True))
    SupplierCategory.objects.bulk_create(
        SupplierCategory(supplier=organization, category_id=category_id)
        for category_id in category_ids - existing
    )
