import os
from io import StringIO
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import SimpleTestCase, TestCase

from accounts.models import Organization, OrganizationMembership
from bidxchange.management.commands.seed_demo_data import (
    CLOSED_QUOTE_TITLE,
    DRAFT_QUOTE_TITLE,
    OPEN_QUOTE_TITLE,
    cnpj_with_check_digits,
)
from bidxchange.models import Message, Proposal, Quote, SupplierReview
from scripts import vercel_build

PATTERN = "demo+fornecedor{n}@example.com"
PASSWORD = "Fornecedor@2026"


class SeedDemoDataCommandTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            email="instituicao@example.com",
            password="Senha@12345",
            full_name="Responsável da Escola",
        )
        self.institution = Organization.objects.create(
            kind=Organization.Kind.INSTITUTION,
            legal_name="Escola de Testes",
            cnpj="11222333000181",
            email="escola@example.com",
            phone="+5511999999999",
            address="Rua A, 1",
        )
        OrganizationMembership.objects.create(
            organization=self.institution,
            user=self.user,
            role=OrganizationMembership.Role.OWNER,
        )

    def run_command(self, email="instituicao@example.com", **options):
        stderr = StringIO()
        call_command(
            "seed_demo_data",
            institution_email=email,
            supplier_email_pattern=PATTERN,
            supplier_password=PASSWORD,
            stdout=StringIO(),
            stderr=stderr,
            **options,
        )
        return stderr.getvalue()

    def test_creates_coherent_scenario_once(self):
        self.run_command()
        self.run_command()

        quotes = Quote.objects.filter(institution=self.institution)
        self.assertEqual(quotes.count(), 3)
        closed = quotes.get(title=CLOSED_QUOTE_TITLE)
        self.assertEqual(closed.status, Quote.Status.CLOSED_WITH_WINNER)
        self.assertEqual(closed.winning_proposal.status, Proposal.Status.SELECTED)
        self.assertEqual(
            closed.proposals.filter(status=Proposal.Status.REJECTED).count(), 1
        )
        conversation = closed.winning_proposal.conversation
        self.assertEqual(Message.objects.filter(conversation=conversation).count(), 6)
        review = SupplierReview.objects.get(quote=closed)
        self.assertEqual(review.supplier, closed.winning_proposal.supplier)

        open_quote = quotes.get(title=OPEN_QUOTE_TITLE)
        self.assertTrue(open_quote.is_accepting_proposals)
        self.assertEqual(
            open_quote.proposals.filter(status=Proposal.Status.ACTIVE).count(), 2
        )
        self.assertEqual(quotes.get(title=DRAFT_QUOTE_TITLE).status, "DRAFT")

        suppliers = get_user_model().objects.filter(email__startswith="demo+")
        self.assertEqual(suppliers.count(), 3)
        for supplier_user in suppliers:
            self.assertTrue(supplier_user.is_active)
            self.assertIsNotNone(supplier_user.email_verified_at)
            self.assertTrue(supplier_user.check_password(PASSWORD))

    def test_skips_and_describes_unknown_institution_user(self):
        output = self.run_command(email="ninguem@example.com")
        self.assertIn("ninguem@example.com: conta inexistente.", output)
        self.assertFalse(Quote.objects.exists())
        self.assertFalse(get_user_model().objects.filter(email__startswith="demo+"))

    def test_skips_and_describes_supplier_user_as_institution(self):
        self.run_command()
        output = self.run_command(email="demo+fornecedor1@example.com")
        self.assertIn("nenhum vínculo ativo do tipo instituição de ensino", output)
        self.assertIn("TecnoSul Informática (Fornecedor", output)
        self.assertEqual(Quote.objects.count(), 3)

    def test_existing_supplier_wins_closed_quote_and_bids_on_open_one(self):
        supplier_user = get_user_model().objects.create_user(
            email="fornecedor@example.com",
            password="Senha@12345",
            full_name="Matheus Fornecedor",
        )
        supplier = Organization.objects.create(
            kind=Organization.Kind.SUPPLIER,
            legal_name="Fornecedor Real Ltda.",
            cnpj="11444777000161",
            email="fornecedor@example.com",
            phone="+5511988887777",
            address="Rua B, 2",
        )
        OrganizationMembership.objects.create(
            organization=supplier,
            user=supplier_user,
            role=OrganizationMembership.Role.OWNER,
        )

        self.run_command(winner_supplier_email="fornecedor@example.com")

        closed = Quote.objects.get(title=CLOSED_QUOTE_TITLE)
        self.assertEqual(closed.winning_proposal.supplier, supplier)
        self.assertEqual(
            closed.proposals.filter(status=Proposal.Status.REJECTED).count(), 2
        )
        messages = Message.objects.filter(
            conversation=closed.winning_proposal.conversation
        )
        self.assertTrue(messages.filter(sender=supplier_user).exists())
        self.assertTrue(messages.first().content.startswith("Olá, Matheus!"))
        self.assertEqual(SupplierReview.objects.get(quote=closed).supplier, supplier)
        open_quote = Quote.objects.get(title=OPEN_QUOTE_TITLE)
        self.assertEqual(open_quote.proposals.count(), 3)
        self.assertTrue(supplier_user.check_password("Senha@12345"))

    def test_skips_when_winner_is_not_a_supplier(self):
        output = self.run_command(winner_supplier_email="instituicao@example.com")
        self.assertIn("nenhum vínculo ativo do tipo fornecedor", output)
        self.assertFalse(Quote.objects.exists())

    def test_cnpj_check_digits(self):
        self.assertEqual(cnpj_with_check_digits("112223330001"), "11222333000181")


class VercelBuildDemoSeedTests(SimpleTestCase):
    def build_commands(self, extra_environment):
        environment = {
            "VERCEL_ENV": "production",
            "DATABASE_MIGRATION_URL": "synthetic",
            **extra_environment,
        }
        with (
            patch.dict(os.environ, environment),
            patch.object(vercel_build.subprocess, "run") as run,
        ):
            if "DEMO_SEED_INSTITUTION_EMAIL" not in extra_environment:
                os.environ.pop("DEMO_SEED_INSTITUTION_EMAIL", None)
            vercel_build.main()
        return [call.args[0][2] for call in run.call_args_list]

    def test_build_skips_seed_by_default(self):
        self.assertEqual(self.build_commands({}), ["collectstatic", "migrate_release"])

    def test_build_runs_seed_after_migrations_when_requested(self):
        commands = self.build_commands(
            {"DEMO_SEED_INSTITUTION_EMAIL": "escola@example.com"}
        )
        self.assertEqual(
            commands, ["collectstatic", "migrate_release", "seed_demo_data"]
        )
