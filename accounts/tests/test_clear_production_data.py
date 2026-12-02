from datetime import timedelta
from io import StringIO
from unittest.mock import patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import connection, connections
from django.test import TransactionTestCase
from django.test.utils import CaptureQueriesContext
from django.utils import timezone

from accounts.models import Organization, User
from bidxchange.models import Category, Conversation, Message, Proposal, Quote


class ClearProductionDataTests(TransactionTestCase):
    databases = {"default", "migration"}

    def setUp(self):
        self.user = User.objects.create_user(
            email="cleanup@example.com", password="irrelevant", full_name="Cleanup"
        )
        self.organization = Organization.objects.create(
            kind=Organization.Kind.INSTITUTION,
            legal_name="Organização de teste",
            cnpj="12345678000191",
            email="org@example.com",
            phone="11999999999",
            address="Endereço de teste",
        )
        self.category = Category.objects.create(name="Catálogo", slug="catalogo")

    def call_command_as_production(self, **options):
        with patch(
            "accounts.management.commands.clear_production_data.settings.ENVIRONMENT",
            "production",
        ):
            call_command("clear_production_data", database="migration", **options)

    @staticmethod
    def confirmed_target():
        db = connection.settings_dict
        return f"{db['NAME']}@{db['HOST']}:{db['PORT'] or '5432'}"

    def test_preview_environment_is_refused_even_with_valid_database(self):
        with patch(
            "accounts.management.commands.clear_production_data.settings.ENVIRONMENT",
            "preview",
        ):
            with self.assertRaisesMessage(CommandError, "DJANGO_ENV=production"):
                call_command("clear_production_data", database="migration")
        self.assertTrue(User.objects.filter(pk=self.user.pk).exists())

    def test_default_mode_prints_counts_without_writing(self):
        output = StringIO()
        with CaptureQueriesContext(connections["migration"]) as captured:
            self.call_command_as_production(stdout=output)

        self.assertIn("accounts.User: 1", output.getvalue())
        self.assertIn(f"Alvo direto: {self.confirmed_target()}", output.getvalue())
        self.assertIn("Prévia somente leitura", output.getvalue())
        self.assertFalse(
            any(
                query["sql"].lstrip().upper().startswith(("DELETE", "UPDATE"))
                for query in captured
            )
        )
        self.assertTrue(User.objects.filter(pk=self.user.pk).exists())
        self.assertTrue(Category.objects.filter(pk=self.category.pk).exists())

    def test_execute_requires_exact_endpoint_target_before_counting(self):
        with self.assertRaisesMessage(CommandError, "alvo direto exibido"):
            self.call_command_as_production(
                execute=True,
                confirm_target="wrong",
                writes_paused=True,
            )
        self.assertTrue(User.objects.filter(pk=self.user.pk).exists())

    def test_execute_requires_writers_to_be_paused(self):
        with self.assertRaisesMessage(CommandError, "--writes-paused"):
            self.call_command_as_production(
                execute=True,
                confirm_target=self.confirmed_target(),
            )
        self.assertTrue(User.objects.filter(pk=self.user.pk).exists())

    def test_execute_clears_operational_rows_and_preserves_catalog(self):
        supplier = Organization.objects.create(
            kind=Organization.Kind.SUPPLIER,
            legal_name="Fornecedor de teste",
            cnpj="12345678000192",
            email="supplier@example.com",
            phone="11999999998",
            address="Endereço do fornecedor",
        )
        now = timezone.now()
        quote = Quote.objects.create(
            institution=self.organization,
            category=self.category,
            created_by=self.user,
            title="Cotação de teste",
            description="Descrição",
            quantity=1,
            unit="unidade",
            opens_at=now,
            closes_at=now + timedelta(days=2),
            delivery_deadline=(now + timedelta(days=4)).date(),
        )
        proposal = Proposal.objects.create(
            quote=quote,
            supplier=supplier,
            submitted_by=self.user,
            amount="10.00",
            delivery_date=quote.delivery_deadline,
            payment_terms="À vista",
            issues_tax_document=True,
            status=Proposal.Status.SELECTED,
        )
        quote.winning_proposal = proposal
        quote.save(update_fields=["winning_proposal"])
        conversation = Conversation.objects.create(
            proposal=proposal, opened_by=self.user
        )
        Message.objects.create(
            conversation=conversation,
            sender=self.user,
            content="Mensagem privada de teste",
        )

        self.call_command_as_production(
            execute=True,
            confirm_target=self.confirmed_target(),
            writes_paused=True,
            stdout=StringIO(),
        )

        self.assertFalse(User.objects.filter(pk=self.user.pk).exists())
        self.assertFalse(Organization.objects.filter(pk=self.organization.pk).exists())
        self.assertFalse(Quote.objects.filter(pk=quote.pk).exists())
        self.assertFalse(Proposal.objects.filter(pk=proposal.pk).exists())
        self.assertFalse(Conversation.objects.filter(pk=conversation.pk).exists())
        self.assertFalse(
            Message.objects.filter(conversation_id=conversation.pk).exists()
        )
        self.assertTrue(Category.objects.filter(pk=self.category.pk).exists())
