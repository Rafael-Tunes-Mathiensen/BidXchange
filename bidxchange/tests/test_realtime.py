from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from asgiref.sync import async_to_sync
from channels.auth import AuthMiddlewareStack
from channels.db import database_sync_to_async
from channels.layers import get_channel_layer
from channels.testing import WebsocketCommunicator
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.sessions.models import Session
from django.db import transaction
from django.test import Client, TransactionTestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.membership import ACTIVE_ORGANIZATION_SESSION_KEY
from accounts.models import Organization, OrganizationMembership
from accounts.services.administration import set_account_active
from bidxchange.consumers import WorkspaceConsumer
from bidxchange.realtime import (
    organization_group,
    revoke_workspace_access,
    user_group,
)


@override_settings(
    CHANNEL_LAYERS={"default": {"BACKEND": "channels.layers.InMemoryChannelLayer"}},
    ENABLE_REALTIME=True,
)
class WorkspaceConsumerTests(TransactionTestCase):
    def test_logout_blocks_old_socket_and_new_connections(self):
        for trigger in ("heartbeat", "event"):
            with self.subTest(trigger=trigger):
                self.client.force_login(self.user)
                session_key = self.client.session.session_key
                async_to_sync(self._assert_invalid_session)(
                    session_key,
                    lambda: self.client.post(reverse("accounts:logout")),
                    trigger,
                )

    def test_expired_session_blocks_private_event(self):
        async_to_sync(self._assert_invalid_session)(
            self.session.session_key,
            lambda: Session.objects.filter(session_key=self.session.session_key).update(
                expire_date=timezone.now()
            ),
            "event",
        )

    def test_password_change_blocks_old_socket(self):
        def change_password():
            self.user.set_password("Nova-Senha-Realtime-2026!")
            self.user.save(update_fields=["password"])

        async_to_sync(self._assert_invalid_session)(
            self.session.session_key, change_password, "heartbeat", all_sessions=True
        )

    def _socket(self, session_key):
        return WebsocketCommunicator(
            AuthMiddlewareStack(WorkspaceConsumer.as_asgi()),
            "/ws/atualizacoes/",
            headers=[
                (b"cookie", f"{settings.SESSION_COOKIE_NAME}={session_key}".encode())
            ],
        )

    async def _assert_invalid_session(
        self, session_key, invalidate, trigger, all_sessions=False
    ):
        socket = self._socket(session_key)
        self.assertTrue((await socket.connect())[0])
        await socket.receive_json_from()
        other_client = Client()
        await database_sync_to_async(other_client.force_login)(self.user)
        other_key = await database_sync_to_async(
            lambda: other_client.session.session_key
        )()
        other_socket = self._socket(other_key)
        self.assertTrue((await other_socket.connect())[0])
        await other_socket.receive_json_from()
        await database_sync_to_async(invalidate)()
        if trigger == "heartbeat":
            await socket.send_json_to({"type": "heartbeat"})
        else:
            await get_channel_layer().group_send(
                organization_group(self.organization.pk),
                {"type": "realtime.event", "payload": {"type": "resource.changed"}},
            )
        self.assertEqual(
            await socket.receive_output(), {"type": "websocket.close", "code": 4403}
        )
        await socket.disconnect()
        reconnect = self._socket(session_key)
        self.assertFalse((await reconnect.connect())[0])
        await reconnect.disconnect()
        if trigger == "event":
            self.assertEqual(
                await other_socket.receive_json_from(), {"type": "resource.changed"}
            )
        await other_socket.send_json_to({"type": "heartbeat"})
        if all_sessions:
            self.assertEqual(
                await other_socket.receive_output(),
                {"type": "websocket.close", "code": 4403},
            )
        else:
            self.assertEqual(
                await other_socket.receive_json_from(), {"type": "heartbeat"}
            )
        await other_socket.disconnect()

    def setUp(self):
        self.user = get_user_model().objects.create_user(
            email="realtime@example.com",
            full_name="Pessoa em Tempo Real",
            password="Senha-Realtime-2026!",
        )
        self.organization = Organization.objects.create(
            kind=Organization.Kind.INSTITUTION,
            legal_name="Instituição WebSocket",
            cnpj="12345678000888",
            email="realtime-org@example.com",
            address="Rua WebSocket, 1",
        )
        OrganizationMembership.objects.create(
            organization=self.organization,
            user=self.user,
            role=OrganizationMembership.Role.OWNER,
        )
        self.client.force_login(self.user)
        self.session = self.client.session
        self.session[ACTIVE_ORGANIZATION_SESSION_KEY] = str(self.organization.pk)
        self.session.save()

    def test_authenticated_member_receives_private_event(self):
        async_to_sync(self._assert_private_event)()

    def test_authenticated_member_receives_heartbeat(self):
        async_to_sync(self._assert_heartbeat)()

    def test_revoked_member_connection_is_closed(self):
        async_to_sync(self._assert_revoked_member_connection_is_closed)()

    def test_revoked_member_does_not_receive_organization_event(self):
        async_to_sync(self._assert_revoked_member_does_not_receive_organization_event)()

    def test_revoked_member_heartbeat_closes_connection(self):
        async_to_sync(self._assert_revoked_member_heartbeat_closes_connection)()

    def test_suspended_account_connection_closes_immediately(self):
        admin = get_user_model().objects.create_superuser(
            email="admin-realtime@example.com", full_name="Administração"
        )

        async def check():
            socket = self._socket(self.session.session_key)
            self.assertTrue((await socket.connect())[0])
            await socket.receive_json_from()
            await database_sync_to_async(set_account_active)(
                actor=admin, user_id=self.user.pk, is_active=False
            )
            self.assertEqual(
                await socket.receive_output(), {"type": "websocket.close", "code": 4403}
            )
            await socket.disconnect()

        async_to_sync(check)()

    def test_access_revocation_is_published_after_commit(self):
        channel_layer = SimpleNamespace(group_send=AsyncMock())

        with patch("bidxchange.realtime.get_channel_layer", return_value=channel_layer):
            with transaction.atomic():
                revoke_workspace_access(
                    user_id=self.user.pk,
                    organization_id=self.organization.pk,
                )
                channel_layer.group_send.assert_not_awaited()

            channel_layer.group_send.assert_awaited_once_with(
                user_group(self.user.pk),
                {
                    "type": "workspace.access_revoked",
                    "organization_id": str(self.organization.pk),
                },
            )

    async def _assert_private_event(self):
        communicator = WebsocketCommunicator(WorkspaceConsumer.as_asgi(), "/")
        communicator.scope["user"] = self.user
        communicator.scope["session"] = self.session

        connected, _ = await communicator.connect()
        self.assertTrue(connected)
        self.assertEqual(
            await communicator.receive_json_from(),
            {"type": "connection.ready"},
        )
        await get_channel_layer().group_send(
            user_group(self.user.pk),
            {
                "type": "realtime.event",
                "payload": {"type": "notification.created", "title": "Nova oferta"},
            },
        )
        self.assertEqual(
            await communicator.receive_json_from(),
            {"type": "notification.created", "title": "Nova oferta"},
        )
        await communicator.disconnect()

    async def _assert_heartbeat(self):
        communicator = WebsocketCommunicator(WorkspaceConsumer.as_asgi(), "/")
        communicator.scope["user"] = self.user
        communicator.scope["session"] = self.session

        connected, _ = await communicator.connect()
        self.assertTrue(connected)
        await communicator.receive_json_from()
        await communicator.send_json_to({"type": "heartbeat"})
        self.assertEqual(
            await communicator.receive_json_from(),
            {"type": "heartbeat"},
        )
        await communicator.disconnect()

    async def _assert_revoked_member_connection_is_closed(self):
        communicator = WebsocketCommunicator(WorkspaceConsumer.as_asgi(), "/")
        communicator.scope["user"] = self.user
        communicator.scope["session"] = self.session

        connected, _ = await communicator.connect()
        self.assertTrue(connected)
        await communicator.receive_json_from()
        await get_channel_layer().group_send(
            user_group(self.user.pk),
            {
                "type": "workspace.access_revoked",
                "organization_id": str(self.organization.pk),
            },
        )

        self.assertEqual(
            await communicator.receive_output(),
            {"type": "websocket.close", "code": 4403},
        )

    async def _assert_revoked_member_does_not_receive_organization_event(self):
        communicator = WebsocketCommunicator(WorkspaceConsumer.as_asgi(), "/")
        communicator.scope["user"] = self.user
        communicator.scope["session"] = self.session

        connected, _ = await communicator.connect()
        self.assertTrue(connected)
        await communicator.receive_json_from()
        await database_sync_to_async(
            OrganizationMembership.objects.filter(
                user=self.user,
                organization=self.organization,
            ).update
        )(is_active=False)
        await get_channel_layer().group_send(
            organization_group(self.organization.pk),
            {
                "type": "realtime.event",
                "payload": {"type": "resource.changed", "resource": "quotes"},
            },
        )

        self.assertEqual(
            await communicator.receive_output(),
            {"type": "websocket.close", "code": 4403},
        )

    async def _assert_revoked_member_heartbeat_closes_connection(self):
        communicator = WebsocketCommunicator(WorkspaceConsumer.as_asgi(), "/")
        communicator.scope["user"] = self.user
        communicator.scope["session"] = self.session

        connected, _ = await communicator.connect()
        self.assertTrue(connected)
        await communicator.receive_json_from()
        await database_sync_to_async(
            OrganizationMembership.objects.filter(
                user=self.user,
                organization=self.organization,
            ).update
        )(is_active=False)
        await communicator.send_json_to({"type": "heartbeat"})

        self.assertEqual(
            await communicator.receive_output(),
            {"type": "websocket.close", "code": 4403},
        )
