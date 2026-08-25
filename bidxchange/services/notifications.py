"""Criacao consistente de notificacoes para membros de organizacoes."""

from __future__ import annotations

from bidxchange.models import Notification
from bidxchange.realtime import publish_event, user_group
from bidxchange.routing import workspace_reverse


def notify_organization(
    organization,
    *,
    title: str,
    description: str,
    kind: str,
    target_url: str = "",
    exclude_user=None,
) -> int:
    """Notifique membros ativos e retorne quantos registros foram criados."""

    memberships = organization.memberships.filter(
        is_active=True,
        user__is_active=True,
    ).select_related("user")
    if exclude_user is not None:
        memberships = memberships.exclude(user=exclude_user)
    notifications = [
        Notification(
            recipient=membership.user,
            title=title,
            description=description,
            kind=kind,
            target_url=target_url,
        )
        for membership in memberships
    ]
    Notification.objects.bulk_create(notifications)
    for notification in notifications:
        publish_event(
            groups=[user_group(notification.recipient_id)],
            payload={
                "type": "notification.created",
                "id": str(notification.pk),
                "title": notification.title,
                "description": notification.description,
                "kind": notification.kind,
                "url": workspace_reverse(
                    organization,
                    "notification-open",
                    kwargs={"notification_id": notification.pk},
                ),
                "created_at": notification.created_at.isoformat(),
            },
        )
    return len(notifications)
