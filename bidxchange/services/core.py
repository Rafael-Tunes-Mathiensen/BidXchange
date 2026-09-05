"""Consultas e workflows das áreas gerais do espaço autenticado."""

from __future__ import annotations

from django.db import transaction
from django.utils import timezone

from bidxchange.models import SupportRequest
from bidxchange.selectors.core import list_notifications
from bidxchange.services.audit import record_audit


def mark_all_notifications_read(*, user, organization=None) -> int:
    return (
        list_notifications(user=user, organization=organization)
        .filter(
            read_at__isnull=True,
        )
        .update(read_at=timezone.now())
    )


def open_notification(*, notification_id, user, organization=None):
    notification = list_notifications(user=user, organization=organization).get(
        pk=notification_id,
    )
    if notification.read_at is None:
        notification.read_at = timezone.now()
        notification.save(update_fields=["read_at", "updated_at"])
    return notification


@transaction.atomic
def create_support_request(
    *, requester, validated_data: dict, ip_address: str | None = None
):
    support_request = SupportRequest.objects.create(
        requester=requester,
        subject=validated_data["subject"],
        description=validated_data["description"],
        response_email=validated_data["response_email"],
    )
    record_audit(
        actor=requester,
        action="support.requested",
        target_type="core.SupportRequest",
        target_id=support_request.pk,
        ip_address=ip_address,
    )
    return support_request
