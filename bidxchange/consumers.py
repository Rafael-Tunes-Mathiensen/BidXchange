"""Consumidores WebSocket autenticados do espaço de trabalho."""

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer

from accounts.membership import ACTIVE_ORGANIZATION_SESSION_KEY
from accounts.models import OrganizationMembership
from accounts.services.sessions import has_current_session
from bidxchange.realtime import audience_group, organization_group, user_group


@database_sync_to_async
def active_organization_for(user, selected_organization_id):
    memberships = OrganizationMembership.objects.filter(
        user=user,
        user__is_active=True,
        is_active=True,
        organization__is_active=True,
    ).select_related("organization")
    membership = None
    if selected_organization_id:
        membership = memberships.filter(
            organization_id=selected_organization_id
        ).first()
    membership = membership or memberships.first()
    if membership is None:
        return None
    return membership.organization_id, membership.organization.kind


@database_sync_to_async
def has_active_membership(user_id, organization_id) -> bool:
    return OrganizationMembership.objects.filter(
        user_id=user_id,
        user__is_active=True,
        organization_id=organization_id,
        is_active=True,
        organization__is_active=True,
    ).exists()


class WorkspaceConsumer(AsyncJsonWebsocketConsumer):
    """Entregue eventos somente ao usuário e à organização autorizados."""

    async def connect(self):
        user = self.scope["user"]
        if not user.is_authenticated or user.is_staff:
            await self.close(code=4403)
            return

        self.session_key = self.scope["session"].session_key
        if not await database_sync_to_async(has_current_session)(
            self.session_key, user.pk
        ):
            await self.close(code=4403)
            return

        selected_id = self.scope["session"].get(ACTIVE_ORGANIZATION_SESSION_KEY)
        organization = await active_organization_for(user, selected_id)
        if organization is None:
            await self.close(code=4403)
            return

        organization_id, organization_kind = organization
        self.organization_id = str(organization_id)
        self.groups = (
            user_group(user.pk),
            organization_group(organization_id),
            audience_group(organization_kind),
        )
        for group in self.groups:
            await self.channel_layer.group_add(group, self.channel_name)
        await self.accept()
        await self.send_json({"type": "connection.ready"})

    async def has_current_access(self) -> bool:
        if not await database_sync_to_async(has_current_session)(
            self.session_key, self.scope["user"].pk
        ):
            return False
        return await has_active_membership(
            self.scope["user"].pk,
            self.organization_id,
        )

    async def disconnect(self, close_code):
        for group in getattr(self, "groups", ()):
            await self.channel_layer.group_discard(group, self.channel_name)

    async def receive_json(self, content, **kwargs):
        if content.get("type") == "heartbeat":
            if not await self.has_current_access():
                await self.close(code=4403)
                return
            await self.send_json({"type": "heartbeat"})

    async def realtime_event(self, event):
        if not await self.has_current_access():
            await self.close(code=4403)
            return
        await self.send_json(event["payload"])

    async def workspace_access_revoked(self, event):
        if event["organization_id"] in (None, self.organization_id):
            await self.close(code=4403)
