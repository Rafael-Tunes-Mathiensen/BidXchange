"""Remoção periódica de cadastros que nunca confirmaram o e-mail."""

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models.deletion import ProtectedError
from django.utils import timezone

from accounts.models import Organization, OrganizationMembership


def _has_unexpected_relations(instance, allowed):
    """Preserve contas e organizações que já participam de outros fluxos."""

    return any(
        relation.related_model._base_manager.filter(
            **{relation.field.name: instance}
        ).exists()
        for relation in instance._meta.related_objects
        if relation.get_accessor_name() not in allowed
    )


def delete_expired_pending_accounts(*, now=None):
    """Apague cadastros pendentes com pelo menos três dias, sem atividade adicional."""

    cutoff = (now or timezone.now()) - timedelta(days=3)
    user_model = get_user_model()
    candidate_ids = user_model.objects.filter(
        is_active=False,
        email_verified_at__isnull=True,
        date_joined__lte=cutoff,
        is_staff=False,
        is_superuser=False,
    ).values_list("pk", flat=True)
    deleted = 0

    for user_id in candidate_ids.iterator(chunk_size=100):
        try:
            with transaction.atomic():
                user = user_model.objects.select_for_update().filter(pk=user_id).first()
                if (
                    user is None
                    or user.is_active
                    or user.email_verified_at is not None
                    or user.date_joined > cutoff
                    or user.is_staff
                    or user.is_superuser
                ):
                    continue

                memberships = list(
                    OrganizationMembership.objects.filter(user=user).values_list(
                        "organization_id", "role"
                    )
                )
                if (
                    len(memberships) != 1
                    or memberships[0][1] != OrganizationMembership.Role.OWNER
                ):
                    continue

                organization = Organization.objects.select_for_update().get(
                    pk=memberships[0][0]
                )
                if (
                    organization.is_verified
                    or not organization.is_active
                    or organization.memberships.count() != 1
                    or _has_unexpected_relations(
                        user,
                        {
                            "organization_memberships",
                            "email_verification_tokens",
                            "audit_events",
                        },
                    )
                    or _has_unexpected_relations(organization, {"memberships"})
                ):
                    continue

                user.delete()
                organization.delete()
                deleted += 1
        except ProtectedError:
            # Dados operacionais protegidos tornam a conta inadequada para limpeza.
            continue

    return deleted
