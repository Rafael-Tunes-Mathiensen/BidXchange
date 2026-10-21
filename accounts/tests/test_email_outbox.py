from datetime import timedelta
from smtplib import SMTPException
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core import mail
from django.test import TestCase, TransactionTestCase, override_settings
from django.utils import timezone

from accounts.dtos import TeamInvitationRequestDTO
from accounts.models import EmailOutbox, Organization, OrganizationMembership
from accounts.services.invitations import send_team_invitation
from accounts.services.outbox import (
    deliver_pending_emails,
    enqueue_email,
    purge_finished_emails,
)

LOCMEM = "django.core.mail.backends.locmem.EmailBackend"


def make_message(**overrides):
    values = {
        "recipient": "destino@example.com",
        "subject": "Assunto",
        "text_body": "Texto com link de uso único",
        "html_body": "<p>HTML</p>",
    }
    values.update(overrides)
    return enqueue_email(**values)


@override_settings(EMAIL_BACKEND=LOCMEM)
class OutboxDeliveryTests(TestCase):
    def test_delivery_happens_only_after_commit_and_clears_content(self):
        with self.captureOnCommitCallbacks(execute=False) as callbacks:
            message = make_message()

        self.assertEqual(len(mail.outbox), 0)
        for callback in callbacks:
            callback()

        message.refresh_from_db()
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(message.status, EmailOutbox.Status.SENT)
        self.assertEqual(message.text_body, "")
        self.assertEqual(message.html_body, "")
        self.assertEqual(
            mail.outbox[0].extra_headers["Message-ID"].strip("<>"),
            f"{message.pk}@bidxchange",
        )

    def test_smtp_failure_keeps_message_pending_and_retries_later(self):
        with patch(
            "accounts.services.outbox._send", side_effect=SMTPException("timeout")
        ):
            with self.captureOnCommitCallbacks(execute=True):
                message = make_message()

        message.refresh_from_db()
        self.assertEqual(message.status, EmailOutbox.Status.PENDING)
        self.assertEqual(message.attempts, 1)
        self.assertGreater(message.next_attempt_at, timezone.now())
        self.assertIn("SMTPException", message.last_error)
        self.assertEqual(deliver_pending_emails(), 0)

        later = timezone.now() + timedelta(hours=2)
        self.assertEqual(deliver_pending_emails(now=later), 1)
        message.refresh_from_db()
        self.assertEqual(message.status, EmailOutbox.Status.SENT)
        self.assertEqual(len(mail.outbox), 1)

    @override_settings(EMAIL_OUTBOX_MAX_ATTEMPTS=2)
    def test_message_fails_permanently_after_max_attempts(self):
        message = make_message()
        with patch("accounts.services.outbox._send", side_effect=SMTPException("x")):
            for step in range(3):
                deliver_pending_emails(now=timezone.now() + timedelta(days=step + 1))

        message.refresh_from_db()
        self.assertEqual(message.status, EmailOutbox.Status.FAILED)
        self.assertEqual(message.attempts, 2)
        self.assertEqual(message.text_body, "")

    def test_lease_prevents_duplicate_delivery_and_expires_after_worker_crash(self):
        message = make_message()
        EmailOutbox.objects.filter(pk=message.pk).update(
            attempts=1, locked_until=timezone.now() + timedelta(seconds=60)
        )

        self.assertEqual(deliver_pending_emails(), 0)
        self.assertEqual(len(mail.outbox), 0)

        # Um worker reiniciado reassume a mensagem quando o arrendamento vence.
        self.assertEqual(
            deliver_pending_emails(now=timezone.now() + timedelta(seconds=300)), 1
        )
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(deliver_pending_emails(), 0)
        self.assertEqual(len(mail.outbox), 1)

    def test_purge_removes_only_old_finished_messages(self):
        sent = make_message()
        pending = make_message()
        EmailOutbox.objects.filter(pk=sent.pk).update(
            status=EmailOutbox.Status.SENT,
            updated_at=timezone.now() - timedelta(days=30),
        )

        self.assertEqual(purge_finished_emails(), 1)
        self.assertTrue(EmailOutbox.objects.filter(pk=pending.pk).exists())

    def test_smtp_timeout_is_finite(self):
        from django.conf import settings

        self.assertGreater(settings.EMAIL_TIMEOUT, 0)


@override_settings(EMAIL_BACKEND=LOCMEM)
class InvitationOutboxTests(TestCase):
    def setUp(self):
        self.owner = get_user_model().objects.create_user(
            email="dono@example.com", full_name="Dono", password="Senha-Forte-2026!"
        )
        self.organization = Organization.objects.create(
            kind=Organization.Kind.INSTITUTION,
            legal_name="Escola",
            cnpj="12345678000190",
            email="escola@example.com",
            phone="+5511999999999",
            address="Rua Principal, 1",
        )
        OrganizationMembership.objects.create(
            organization=self.organization,
            user=self.owner,
            role=OrganizationMembership.Role.OWNER,
        )
        self.request = TeamInvitationRequestDTO(
            email="convidado@example.com", role=OrganizationMembership.Role.MEMBER
        )

    def invite(self):
        return send_team_invitation(
            site_origin="https://example.com",
            organization=self.organization,
            invitation_request=self.request,
            invited_by=self.owner,
        )

    def test_smtp_failure_still_stores_new_token_and_pending_message(self):
        with patch("accounts.services.outbox._send", side_effect=SMTPException("down")):
            with self.captureOnCommitCallbacks(execute=True):
                first = self.invite()
            first_hash = first.token_hash
            with self.captureOnCommitCallbacks(execute=True):
                second = self.invite()

        second.refresh_from_db()
        self.assertEqual(first.pk, second.pk)
        self.assertNotEqual(first_hash, second.token_hash)
        pending = EmailOutbox.objects.filter(status=EmailOutbox.Status.PENDING)
        self.assertEqual(pending.count(), 2)
        self.assertIn("/convites/", pending.last().text_body)

        self.assertEqual(
            deliver_pending_emails(now=timezone.now() + timedelta(hours=2)), 2
        )
        self.assertEqual(len(mail.outbox), 2)


class RollbackOutboxTests(TransactionTestCase):
    def test_message_is_discarded_with_the_failed_operation(self):
        from django.db import transaction

        with override_settings(EMAIL_BACKEND=LOCMEM):
            with self.assertRaises(RuntimeError):
                with transaction.atomic():
                    make_message()
                    raise RuntimeError("operação falhou")

        self.assertEqual(EmailOutbox.objects.count(), 0)
        self.assertEqual(len(mail.outbox), 0)
