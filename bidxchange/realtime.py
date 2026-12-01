"""Nomes de grupos e publicação de eventos em tempo real."""

from __future__ import annotations

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.conf import settings
from django.db import transaction


def user_group(user_id) -> str:
    return f"user_{str(user_id).replace('-', '')}"


def organization_group(organization_id) -> str:
    return f"organization_{str(organization_id).replace('-', '')}"


def audience_group(organization_kind: str) -> str:
    return f"audience_{organization_kind.lower()}"


def publish_event(*, groups, payload: dict) -> None:
    """Publique somente depois do commit que tornou a alteração visível."""

    if not settings.ENABLE_REALTIME:
        return

    unique_groups = tuple(dict.fromkeys(group for group in groups if group))
    if not unique_groups:
        return

    def send_after_commit():
        channel_layer = get_channel_layer()
        if channel_layer is None:
            return
        for group in unique_groups:
            async_to_sync(channel_layer.group_send)(
                group,
                {"type": "realtime.event", "payload": payload},
            )

    transaction.on_commit(send_after_commit)


def revoke_workspace_access(*, user_id, organization_id=None) -> None:
    """Encerre conexões do usuário, opcionalmente restritas a uma organização."""

    if not settings.ENABLE_REALTIME:
        return

    def send_after_commit():
        channel_layer = get_channel_layer()
        if channel_layer is None:
            return
        async_to_sync(channel_layer.group_send)(
            user_group(user_id),
            {
                "type": "workspace.access_revoked",
                "organization_id": str(organization_id) if organization_id else None,
            },
        )

    transaction.on_commit(send_after_commit, robust=True)


def publish_resource_change(
    *,
    resource: str,
    action: str,
    message: str,
    organization_id=None,
    audience_kind: str = "",
) -> None:
    groups = []
    if organization_id:
        groups.append(organization_group(organization_id))
    if audience_kind:
        groups.append(audience_group(audience_kind))
    publish_event(
        groups=groups,
        payload={
            "type": "resource.changed",
            "resource": resource,
            "action": action,
            "message": message,
        },
    )
