from datetime import timedelta
from unittest.mock import patch
from uuid import uuid4

from django.contrib.auth.models import Permission
from django.core.exceptions import PermissionDenied
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import EmailVerificationToken, Organization, TeamInvitation, User
from accounts.services.administration import set_account_active
from accounts.services.tokens import digest_token
from accounts.services.verification import (
    confirm_account_email,
    find_pending_user_by_email,
    send_account_email_verification,
)
from bidxchange.models import AuditEvent


class AccountAdministrationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.staff = User.objects.create_user(
            email="gestora@example.com", full_name="Gestora", is_staff=True
        )
        cls.staff.user_permissions.add(
            Permission.objects.get(
                content_type__app_label="accounts", codename="change_user"
            )
        )
        cls.support = User.objects.create_user(
            email="suporte@example.com", full_name="Suporte", is_staff=True
        )
        cls.user = User.objects.create_user(
            email="cliente@example.com", full_name="Cliente", password="senha-cliente"
        )
        cls.pending = User.objects.create_user(
            email="pendente@example.com", full_name="Pendente", is_active=False
        )

    def setUp(self):
        self.url = reverse("core:admin-accounts")

    def submit(self, account, operation):
        return self.client.post(self.url, {"account": account, "operation": operation})

    def test_access_requires_staff_and_explicit_permission(self):
        self.assertEqual(self.client.get(self.url).status_code, 302)
        self.user.user_permissions.set(self.staff.user_permissions.all())
        for actor in (self.user, self.support):
            with self.subTest(actor=actor):
                self.client.force_login(actor)
                self.assertEqual(self.client.get(self.url).status_code, 403)
                self.assertEqual(
                    self.submit(self.user.pk, "deactivate").status_code, 403
                )
                with self.assertRaises(PermissionDenied):
                    set_account_active(
                        actor=actor, user_id=self.user.pk, is_active=False
                    )
        self.assertNotContains(self.client.get(reverse("core:admin-support")), self.url)
        self.user.refresh_from_db()
        self.assertTrue(self.user.is_active)

    def test_staff_sees_product_accounts_and_needs_csrf_to_change_state(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.staff)
        response = client.get(self.url)
        self.assertContains(response, "Contas de usuários")
        self.assertContains(response, self.user.email)
        self.assertContains(response, "Desativar conta")
        self.assertContains(response, "Aguardando confirmação")
        self.assertNotContains(response, self.support.email)
        self.assertNotContains(response, f'value="{self.pending.pk}"')
        self.assertEqual(
            client.post(
                self.url, {"account": self.user.pk, "operation": "deactivate"}
            ).status_code,
            403,
        )
        self.user.refresh_from_db()
        self.assertTrue(self.user.is_active)

    def test_disallows_pending_privileged_and_invalid_targets(self):
        self.client.force_login(self.staff)
        for account, operation, status in (
            (self.pending.pk, "activate", 400),
            (self.support.pk, "deactivate", 403),
            ("id inválido", "deactivate", 400),
            (self.user.pk, "toggle", 400),
            (uuid4(), "deactivate", 404),
        ):
            with self.subTest(account=account, operation=operation):
                self.assertEqual(self.submit(account, operation).status_code, status)
        self.pending.refresh_from_db()
        self.assertTrue(self.pending.is_registration_pending)
        self.assertFalse(AuditEvent.objects.filter(actor=self.staff).exists())

    def test_suspension_and_reactivation_are_audited_and_old_sessions_stay_invalid(
        self,
    ):
        self.client.force_login(self.staff)
        used_session = Client()
        dormant_session = Client()
        for client in (used_session, dormant_session):
            client.force_login(self.user)
        workspace = reverse("core:workspace-unavailable")
        self.assertEqual(used_session.get(workspace).status_code, 200)

        self.assertRedirects(self.submit(self.user.pk, "deactivate"), self.url)
        self.assertRedirects(self.submit(self.user.pk, "deactivate"), self.url)
        self.user.refresh_from_db()
        revoked_at = self.user.access_revoked_at
        self.assertIsNotNone(revoked_at)
        self.assertFalse(self.user.is_active)
        self.assertFalse(self.user.is_registration_pending)
        self.assertIsNone(self.user.email_verified_at)
        self.assertEqual(used_session.get(workspace).status_code, 302)
        self.assertFalse(
            Client().login(username=self.user.email, password="senha-cliente")
        )
        self.assertContains(self.client.get(self.url), "Ativar conta")

        self.assertRedirects(self.submit(self.user.pk, "activate"), self.url)
        self.user.refresh_from_db()
        self.assertTrue(self.user.is_active)
        self.assertEqual(self.user.access_revoked_at, revoked_at)
        self.assertEqual(dormant_session.get(workspace).status_code, 302)
        self.assertTrue(
            dormant_session.login(username=self.user.email, password="senha-cliente")
        )
        self.assertEqual(dormant_session.get(workspace).status_code, 200)

        events = AuditEvent.objects.filter(actor=self.staff).order_by("created_at")
        self.assertEqual(
            list(events.values_list("action", "target_type", "target_id", "metadata")),
            [
                (
                    "account.deactivated",
                    "accounts.User",
                    str(self.user.pk),
                    {"previous_is_active": True, "is_active": False},
                ),
                (
                    "account.activated",
                    "accounts.User",
                    str(self.user.pk),
                    {"previous_is_active": False, "is_active": True},
                ),
            ],
        )

    def test_suspended_legacy_account_cannot_reenter_email_confirmation(self):
        self.client.force_login(self.staff)
        raw_token = "confirmacao-sintetica"
        verification = EmailVerificationToken.objects.create(
            user=self.user,
            token_hash=digest_token(raw_token),
            expires_at=timezone.now() + timedelta(hours=1),
        )
        self.assertEqual(self.submit(self.user.pk, "deactivate").status_code, 302)
        self.assertIsNone(find_pending_user_by_email(self.user.email))
        self.assertIsNone(confirm_account_email(raw_token=raw_token))
        self.assertFalse(
            send_account_email_verification(
                user=self.user, site_origin="http://testserver"
            )
        )
        self.user.refresh_from_db()
        verification.refresh_from_db()
        self.assertFalse(self.user.is_active)
        self.assertIsNotNone(verification.used_at)

    def test_audit_failure_rolls_back_suspension(self):
        with patch(
            "accounts.services.administration.record_audit", side_effect=ValueError
        ):
            with self.assertRaises(ValueError):
                set_account_active(
                    actor=self.staff, user_id=self.user.pk, is_active=False
                )
        self.user.refresh_from_db()
        self.assertTrue(self.user.is_active)
        self.assertIsNone(self.user.access_revoked_at)

    def test_invitation_does_not_offer_email_confirmation_to_suspended_account(self):
        organization = Organization.objects.create(
            kind=Organization.Kind.INSTITUTION,
            legal_name="Instituição de teste",
            cnpj="12345678000811",
        )
        raw_token = "convite-sintetico"
        invitation = TeamInvitation.objects.create(
            organization=organization,
            email=self.user.email,
            token_hash=digest_token(raw_token),
            sent_at=timezone.now(),
            expires_at=timezone.now() + timedelta(hours=1),
        )
        set_account_active(actor=self.staff, user_id=self.user.pk, is_active=False)
        url = reverse("accounts:invitation-accept", kwargs={"token": raw_token})
        self.assertContains(self.client.get(url), "O acesso a esta conta está suspenso")
        self.assertNotContains(self.client.get(url), "Confirmar minha conta")
        self.assertEqual(self.client.post(url).status_code, 403)
        invitation.refresh_from_db()
        self.assertIsNone(invitation.accepted_at)

    def test_reactivated_session_accepts_secret_key_rotation(self):
        set_account_active(actor=self.staff, user_id=self.user.pk, is_active=False)
        set_account_active(actor=self.staff, user_id=self.user.pk, is_active=True)
        self.user.refresh_from_db()
        with override_settings(SECRET_KEY="previous-test-key"):
            self.client.force_login(self.user)
        with override_settings(
            SECRET_KEY="rotated-test-key", SECRET_KEY_FALLBACKS=["previous-test-key"]
        ):
            self.assertEqual(
                self.client.get(reverse("core:workspace-unavailable")).status_code, 200
            )
