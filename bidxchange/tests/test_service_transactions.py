"""Rollback e publicação após commit nos workflows extraídos das views."""

from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from django.contrib.auth import get_user_model
from django.db import connections, transaction
from django.test import TransactionTestCase, override_settings
from django.utils import timezone

from accounts.models import Organization, OrganizationMembership
from bidxchange.models import (
    AuditEvent,
    Category,
    Conversation,
    Message,
    Notification,
    Proposal,
    Quote,
)
from bidxchange.realtime import audience_group, organization_group
from bidxchange.services.chat import send_message
from bidxchange.services.proposals import select_winning_proposal, submit_proposal
from bidxchange.services.quotes import create_quote


@override_settings(
    ENABLE_REALTIME=True,
    CHANNEL_LAYERS={"default": {"BACKEND": "channels.layers.InMemoryChannelLayer"}},
)
class ServiceTransactionTests(TransactionTestCase):
    def setUp(self):
        user_model = get_user_model()
        self.actor = user_model.objects.create_user(
            email="workflow-institution@example.com", full_name="Instituição"
        )
        self.supplier_user = user_model.objects.create_user(
            email="workflow-supplier@example.com", full_name="Fornecedor"
        )
        self.institution = Organization.objects.create(
            kind=Organization.Kind.INSTITUTION,
            legal_name="Instituição Transações",
            cnpj="11222333000181",
            email="institution-transactions@example.com",
            address="Rua Instituição, 1",
        )
        self.supplier = Organization.objects.create(
            kind=Organization.Kind.SUPPLIER,
            legal_name="Fornecedor Transações",
            cnpj="45985433000106",
            email="supplier-transactions@example.com",
            address="Rua Fornecedor, 2",
        )
        for organization, user in (
            (self.institution, self.actor),
            (self.supplier, self.supplier_user),
        ):
            OrganizationMembership.objects.create(
                organization=organization,
                user=user,
                role=OrganizationMembership.Role.OWNER,
            )
        category = Category.objects.create(name="Transações", slug="transactions")
        now = timezone.now()
        self.quote_data = {
            "title": "Nova cotação transacional",
            "category": category,
            "description": "Equipamentos para a instituição.",
            "quantity": Decimal("1"),
            "unit": "unidades",
            "urgency": Quote.Urgency.NORMAL,
            "closes_at": now + timedelta(days=2),
            "delivery_deadline": (now + timedelta(days=7)).date(),
        }
        self.quote = Quote.objects.create(
            **{**self.quote_data, "title": "Cotação existente"},
            institution=self.institution,
            created_by=self.actor,
            opens_at=now - timedelta(hours=1),
            status=Quote.Status.OPEN,
        )
        self.proposal_data = {
            "amount": Decimal("100.00"),
            "delivery_date": (now + timedelta(days=5)).date(),
            "payment_terms": "30 dias",
            "brand": "Marca de teste",
            "notes": "Frete incluso.",
            "issues_tax_document": True,
        }
        self.proposal = Proposal.objects.create(
            **self.proposal_data,
            quote=self.quote,
            supplier=self.supplier,
            submitted_by=self.supplier_user,
            status=Proposal.Status.ACTIVE,
        )

    def _submit_in_other_connection(self, quote):
        try:
            return submit_proposal(
                validated_data={**self.proposal_data, "amount": Decimal("90.00")},
                quote=quote,
                supplier=self.supplier,
                actor=self.supplier_user,
            )
        finally:
            connections.close_all()

    def _select_in_other_connection(self, proposal_id=None):
        try:
            return select_winning_proposal(
                proposal_id=proposal_id or self.proposal.pk,
                institution=self.institution,
                actor=self.actor,
            )
        finally:
            connections.close_all()

    def test_quote_lock_serializes_same_quote_without_blocking_another_quote(self):
        other_quote = Quote.objects.create(
            **self.quote_data,
            institution=self.institution,
            created_by=self.actor,
            opens_at=timezone.now() - timedelta(hours=1),
            status=Quote.Status.OPEN,
        )

        with ThreadPoolExecutor(max_workers=2) as pool:
            with transaction.atomic():
                Quote.objects.select_for_update().get(pk=self.quote.pk)
                same_quote = pool.submit(self._submit_in_other_connection, self.quote)
                other_business = pool.submit(
                    self._submit_in_other_connection, other_quote
                )

                other_business.result(timeout=10)
                self.assertFalse(same_quote.done())
                Quote.objects.filter(pk=self.quote.pk).update(
                    status=Quote.Status.CLOSED_WITHOUT_WINNER
                )

            with self.assertRaisesMessage(
                ValueError, "A cotação não está recebendo propostas."
            ):
                same_quote.result(timeout=10)

        self.assertEqual(
            Proposal.objects.filter(
                quote=other_quote, status=Proposal.Status.ACTIVE
            ).count(),
            1,
        )
        self.proposal.refresh_from_db()
        self.assertEqual(self.proposal.status, Proposal.Status.ACTIVE)

    def test_selection_rechecks_proposal_after_waiting_for_quote_lock(self):
        with ThreadPoolExecutor(max_workers=1) as pool:
            with transaction.atomic():
                Quote.objects.select_for_update().get(pk=self.quote.pk)
                selecting = pool.submit(self._select_in_other_connection)
                Proposal.objects.filter(pk=self.proposal.pk).update(
                    status=Proposal.Status.SUPERSEDED
                )

            with self.assertRaises(Proposal.DoesNotExist):
                selecting.result(timeout=10)

        self.quote.refresh_from_db()
        self.assertEqual(self.quote.status, Quote.Status.OPEN)
        self.assertIsNone(self.quote.winning_proposal_id)

    def test_organization_lock_does_not_block_proposal_workflows(self):
        # A notificação grava uma FK para a organização; isolamos esse efeito
        # para medir apenas os locks explícitos dos serviços de propostas.
        with patch("bidxchange.services.proposals.notify_organization"):
            with ThreadPoolExecutor(max_workers=1) as pool:
                with transaction.atomic():
                    Organization.objects.select_for_update().get(pk=self.institution.pk)
                    submitted = pool.submit(
                        self._submit_in_other_connection, self.quote
                    )
                    replacement, previous = submitted.result(timeout=10)

                self.assertEqual(previous.pk, self.proposal.pk)
                self.assertEqual(replacement.status, Proposal.Status.ACTIVE)

                with transaction.atomic():
                    Organization.objects.select_for_update().get(pk=self.supplier.pk)
                    selected = pool.submit(
                        self._select_in_other_connection, replacement.pk
                    )
                    winner, _ = selected.result(timeout=10)

        self.assertEqual(winner.pk, replacement.pk)
        self.quote.refresh_from_db()
        self.assertEqual(self.quote.status, Quote.Status.CLOSED_WITH_WINNER)

    def test_quote_is_rolled_back_when_audit_fails(self):
        with (
            patch("bidxchange.services.quotes.record_audit", side_effect=RuntimeError),
            self.assertRaises(RuntimeError),
        ):
            create_quote(
                institution=self.institution,
                actor=self.actor,
                validated_data=self.quote_data,
                publish=True,
            )

        self.assertEqual(Quote.objects.count(), 1)
        self.assertFalse(AuditEvent.objects.exists())

    def test_failed_submission_restores_previous_offer_and_removes_audit(self):
        with (
            patch(
                "bidxchange.services.proposals.notify_organization",
                side_effect=RuntimeError,
            ),
            self.assertRaises(RuntimeError),
        ):
            submit_proposal(
                validated_data={**self.proposal_data, "amount": Decimal("90.00")},
                quote=self.quote,
                supplier=self.supplier,
                actor=self.supplier_user,
            )

        self.proposal.refresh_from_db()
        self.assertEqual(self.proposal.status, Proposal.Status.ACTIVE)
        self.assertEqual(self.proposal.amount, Decimal("100.00"))
        self.assertEqual(Proposal.objects.count(), 1)
        self.assertFalse(AuditEvent.objects.exists())

    def test_submission_revalidates_locked_quote_state(self):
        Quote.objects.filter(pk=self.quote.pk).update(status=Quote.Status.DRAFT)

        with self.assertRaisesRegex(
            ValueError,
            "A cotação não está recebendo propostas.",
        ):
            submit_proposal(
                validated_data={**self.proposal_data, "amount": Decimal("90.00")},
                quote=self.quote,
                supplier=self.supplier,
                actor=self.supplier_user,
            )

        self.proposal.refresh_from_db()
        self.assertEqual(self.proposal.status, Proposal.Status.ACTIVE)
        self.assertEqual(Proposal.objects.count(), 1)
        self.assertFalse(AuditEvent.objects.exists())

    def test_submission_revalidates_institution_activity(self):
        Organization.objects.filter(pk=self.institution.pk).update(is_active=False)

        with self.assertRaisesRegex(
            ValueError,
            "A cotação não está recebendo propostas.",
        ):
            submit_proposal(
                validated_data={**self.proposal_data, "amount": Decimal("90.00")},
                quote=self.quote,
                supplier=self.supplier,
                actor=self.supplier_user,
            )

        self.proposal.refresh_from_db()
        self.assertEqual(self.proposal.status, Proposal.Status.ACTIVE)
        self.assertEqual(Proposal.objects.count(), 1)
        self.assertFalse(AuditEvent.objects.exists())

    def test_message_failure_rolls_back_notifications_and_discards_publication(self):
        self.proposal.status = Proposal.Status.SELECTED
        self.proposal.save(update_fields=["status"])
        self.quote.status = Quote.Status.CLOSED_WITH_WINNER
        self.quote.winning_proposal = self.proposal
        self.quote.save(update_fields=["status", "winning_proposal"])
        conversation = Conversation.objects.create(
            proposal=self.proposal, opened_by=self.actor
        )
        channel_layer = SimpleNamespace(group_send=AsyncMock())
        with (
            patch("bidxchange.realtime.get_channel_layer", return_value=channel_layer),
            patch("bidxchange.services.chat.record_audit", side_effect=RuntimeError),
            self.assertRaises(RuntimeError),
        ):
            send_message(
                validated_data={"content": "Podemos confirmar a entrega?"},
                conversation=conversation,
                sender=self.actor,
                sender_organization=self.institution,
            )

        self.assertFalse(Message.objects.exists())
        self.assertFalse(Notification.objects.exists())
        self.assertFalse(AuditEvent.objects.exists())
        channel_layer.group_send.assert_not_awaited()

    def test_quote_publication_waits_for_the_outer_transaction_commit(self):
        channel_layer = SimpleNamespace(group_send=AsyncMock())
        with patch("bidxchange.realtime.get_channel_layer", return_value=channel_layer):
            with transaction.atomic():
                quote = create_quote(
                    institution=self.institution,
                    actor=self.actor,
                    validated_data=self.quote_data,
                    publish=True,
                )
                self.assertTrue(Quote.objects.filter(pk=quote.pk).exists())
                channel_layer.group_send.assert_not_awaited()

            self.assertEqual(channel_layer.group_send.await_count, 2)
            self.assertEqual(
                {call.args[0] for call in channel_layer.group_send.await_args_list},
                {
                    organization_group(self.institution.pk),
                    audience_group(Organization.Kind.SUPPLIER),
                },
            )
            self.assertEqual(
                channel_layer.group_send.await_args.args[1]["payload"]["action"],
                "created",
            )
        self.assertTrue(
            AuditEvent.objects.filter(
                action="quote.created", target_id=str(quote.pk)
            ).exists()
        )
