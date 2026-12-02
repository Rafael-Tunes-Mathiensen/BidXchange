"""Encerramento automático de cotações após a janela de decisão."""

from datetime import timedelta
from io import StringIO
from unittest.mock import patch

from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from bidxchange.models import AuditEvent, Notification, Proposal, Quote
from bidxchange.services.quotes import close_expired_quotes
from bidxchange.tests.requirements_fixtures import RequirementScenarioMixin


@override_settings(
    PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"],
    QUOTE_DECISION_WINDOW_DAYS=30,
)
class QuoteAutoCloseTests(RequirementScenarioMixin, TestCase):
    def setUp(self):
        self.build_scenario()
        self.quote = self.make_quote(self.institution, "Cotação vencida")
        self.deadline = self.quote.closes_at

    def test_keeps_quote_open_before_and_during_decision_window(self):
        for moment in (
            self.deadline - timedelta(hours=1),
            self.deadline + timedelta(days=29, hours=23),
        ):
            with self.subTest(moment=moment):
                self.assertEqual(close_expired_quotes(now=moment), 0)
                self.quote.refresh_from_db()
                self.assertEqual(self.quote.status, Quote.Status.OPEN)
                self.assertIsNone(self.quote.closed_at)

    def test_closes_once_after_decision_window(self):
        proposal = self.make_proposal(self.quote, self.supplier, self.supplier_user)
        moment = self.deadline + timedelta(days=30)

        with patch("bidxchange.services.quotes.publish_resource_change") as publish:
            self.assertEqual(close_expired_quotes(now=moment), 1)
        self.assertEqual(close_expired_quotes(now=moment + timedelta(days=1)), 0)
        # Fornecedores também precisam ver a cotação sair da lista de abertas.
        self.assertEqual(publish.call_args.kwargs["audience_kind"], "SUPPLIER")

        self.quote.refresh_from_db()
        self.assertEqual(self.quote.status, Quote.Status.CLOSED_WITHOUT_WINNER)
        self.assertEqual(self.quote.closed_at, moment)
        proposal.refresh_from_db()
        self.assertEqual(proposal.status, Proposal.Status.ACTIVE)
        events = AuditEvent.objects.filter(
            action="quote.auto_closed", target_id=str(self.quote.pk)
        )
        self.assertEqual(events.count(), 1)
        self.assertIsNone(events.get().actor)
        self.assertTrue(Notification.objects.filter(kind="quote.auto_closed").exists())

    def test_ignores_drafts_and_finished_quotes(self):
        self.quote.status = Quote.Status.CANCELLED
        self.quote.save(update_fields=["status"])
        draft = self.make_quote(self.institution, "Rascunho", status=Quote.Status.DRAFT)

        self.assertEqual(
            close_expired_quotes(now=self.deadline + timedelta(days=60)), 0
        )
        draft.refresh_from_db()
        self.assertEqual(draft.status, Quote.Status.DRAFT)

    @override_settings(QUOTE_DECISION_WINDOW_DAYS=0)
    def test_window_is_configurable(self):
        self.assertEqual(close_expired_quotes(now=self.deadline), 1)

    def test_command_and_cron_run_the_routine(self):
        Quote.objects.filter(pk=self.quote.pk).update(
            closes_at=timezone.now() - timedelta(days=31),
            opens_at=timezone.now() - timedelta(days=40),
        )
        output = StringIO()
        call_command("close_expired_quotes", stdout=output)
        self.assertIn("Cotações encerradas: 1.", output.getvalue())

        path = reverse("close-expired-quotes-cron")
        with patch.dict("os.environ", {"CRON_SECRET": "secret-value"}):
            self.assertEqual(self.client.get(path).status_code, 401)
            response = self.client.get(path, HTTP_AUTHORIZATION="Bearer secret-value")
        self.assertEqual(response.status_code, 200)
        self.assertIn("Cotações encerradas: 0.", response.content.decode())
