"""Retenção e execução agendada de cadastros sem confirmação de e-mail."""

from datetime import timedelta
from io import StringIO
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import EmailVerificationToken, Organization, OrganizationMembership
from accounts.services.cleanup import delete_expired_pending_accounts
from bidxchange.models import AuditEvent, Notification


class PendingAccountCleanupTests(TestCase):
    def make_registration(self, email, cnpj, *, age, verified=False):
        user = get_user_model().objects.create_user(
            email=email,
            full_name="Cadastro pendente",
            is_active=False,
            email_verified_at=timezone.now() if verified else None,
        )
        get_user_model().objects.filter(pk=user.pk).update(
            date_joined=timezone.now() - age
        )
        organization = Organization.objects.create(
            kind=Organization.Kind.INSTITUTION,
            legal_name="Instituição teste",
            cnpj=cnpj,
        )
        OrganizationMembership.objects.create(
            organization=organization,
            user=user,
            role=OrganizationMembership.Role.OWNER,
        )
        return user, organization

    def test_removes_old_pending_registration_and_preserves_audit(self):
        user, organization = self.make_registration(
            "old@example.com", "12345678000191", age=timedelta(days=4)
        )
        EmailVerificationToken.objects.create(
            user=user,
            token_hash="a" * 64,
            expires_at=timezone.now() - timedelta(days=2),
        )
        event = AuditEvent.objects.create(
            actor=user,
            action="account.created",
            target_type="accounts.User",
            target_id=str(user.pk),
        )

        out = StringIO()
        call_command("delete_expired_pending_accounts", stdout=out)

        self.assertIn("Contas pendentes removidas: 1", out.getvalue())
        self.assertFalse(get_user_model().objects.filter(pk=user.pk).exists())
        self.assertFalse(Organization.objects.filter(pk=organization.pk).exists())
        self.assertFalse(EmailVerificationToken.objects.exists())
        event.refresh_from_db()
        self.assertIsNone(event.actor)
        self.assertEqual(delete_expired_pending_accounts(), 0)

    def test_preserves_new_pending_and_verified_suspended_accounts(self):
        recent, recent_org = self.make_registration(
            "recent@example.com", "12345678000192", age=timedelta(days=2)
        )
        suspended, suspended_org = self.make_registration(
            "suspended@example.com",
            "12345678000193",
            age=timedelta(days=4),
            verified=True,
        )

        self.assertEqual(delete_expired_pending_accounts(), 0)
        self.assertTrue(get_user_model().objects.filter(pk=recent.pk).exists())
        self.assertTrue(Organization.objects.filter(pk=recent_org.pk).exists())
        self.assertTrue(get_user_model().objects.filter(pk=suspended.pk).exists())
        self.assertTrue(Organization.objects.filter(pk=suspended_org.pk).exists())

    def test_three_day_cutoff_is_inclusive(self):
        now = timezone.now()
        user, _ = self.make_registration(
            "boundary@example.com", "12345678000197", age=timedelta(days=1)
        )
        get_user_model().objects.filter(pk=user.pk).update(
            date_joined=now - timedelta(days=3)
        )

        self.assertEqual(delete_expired_pending_accounts(now=now), 1)
        self.assertFalse(get_user_model().objects.filter(pk=user.pk).exists())

    def test_preserves_suspended_account_without_verified_email(self):
        user, organization = self.make_registration(
            "legacy@example.com", "12345678000198", age=timedelta(days=4)
        )
        get_user_model().objects.filter(pk=user.pk).update(
            access_revoked_at=timezone.now()
        )

        self.assertEqual(delete_expired_pending_accounts(), 0)
        self.assertTrue(get_user_model().objects.filter(pk=user.pk).exists())
        self.assertTrue(Organization.objects.filter(pk=organization.pk).exists())

    def test_preserves_organization_with_another_member(self):
        user, organization = self.make_registration(
            "shared@example.com", "12345678000194", age=timedelta(days=4)
        )
        colleague = get_user_model().objects.create_user(
            email="colleague@example.com", full_name="Colega"
        )
        OrganizationMembership.objects.create(organization=organization, user=colleague)

        self.assertEqual(delete_expired_pending_accounts(), 0)
        self.assertTrue(get_user_model().objects.filter(pk=user.pk).exists())
        self.assertTrue(Organization.objects.filter(pk=organization.pk).exists())

    def test_preserves_organization_with_other_records(self):
        user, organization = self.make_registration(
            "used@example.com", "12345678000195", age=timedelta(days=4)
        )
        notification = Notification.objects.create(
            organization=organization,
            title="Atividade registrada",
            description="Preservar a organização.",
            kind="test",
        )

        self.assertEqual(delete_expired_pending_accounts(), 0)
        self.assertTrue(get_user_model().objects.filter(pk=user.pk).exists())
        self.assertTrue(Notification.objects.filter(pk=notification.pk).exists())

    def test_cron_requires_secret_and_only_accepts_get(self):
        path = reverse("delete-expired-pending-accounts-cron")
        with patch.dict("os.environ", {"CRON_SECRET": ""}):
            self.assertEqual(self.client.get(path).status_code, 401)
        with patch.dict("os.environ", {"CRON_SECRET": "secret-value"}):
            self.assertEqual(self.client.get(path).status_code, 401)
            self.assertEqual(
                self.client.get(path, HTTP_AUTHORIZATION="Bearer wrong").status_code,
                401,
            )
            self.assertEqual(
                self.client.post(
                    path, HTTP_AUTHORIZATION="Bearer secret-value"
                ).status_code,
                405,
            )
            user, _ = self.make_registration(
                "cron@example.com", "12345678000196", age=timedelta(days=4)
            )
            response = self.client.get(path, HTTP_AUTHORIZATION="Bearer secret-value")

        self.assertEqual(response.status_code, 200)
        self.assertFalse(get_user_model().objects.filter(pk=user.pk).exists())
