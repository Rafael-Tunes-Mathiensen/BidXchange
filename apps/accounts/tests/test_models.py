import uuid
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.test import TestCase

from apps.accounts.models import Organization, OrganizationMembership
from apps.chat.models import Conversation, Message
from apps.proposals.models import Proposal
from apps.quotes.models import Category, Quote


class UserModelTests(TestCase):
    def test_user_uses_uuid_and_hashes_password(self):
        user = get_user_model().objects.create_user(
            email="instituicao@example.com",
            full_name="Instituicao Teste",
            password="a-local-test-password",
        )

        self.assertIsInstance(user.pk, uuid.UUID)
        self.assertNotEqual(user.password, "a-local-test-password")
        self.assertTrue(user.check_password("a-local-test-password"))

    def test_only_one_active_owner_is_allowed_per_organization(self):
        first = get_user_model().objects.create_user(
            email="owner-one@example.com", full_name="Owner One"
        )
        second = get_user_model().objects.create_user(
            email="owner-two@example.com", full_name="Owner Two"
        )
        organization = Organization.objects.create(
            kind=Organization.Kind.INSTITUTION,
            legal_name="Escola Teste",
            cnpj="12345678000190",
            email="escola@example.com",
            address="Rua de Teste, 1",
        )
        OrganizationMembership.objects.create(
            organization=organization,
            user=first,
            role=OrganizationMembership.Role.OWNER,
        )

        with self.assertRaises(IntegrityError), transaction.atomic():
            OrganizationMembership.objects.create(
                organization=organization,
                user=second,
                role=OrganizationMembership.Role.OWNER,
            )

    def test_ensure_superuser_uses_environment_without_plaintext_storage(self):
        environment = {
            "DJANGO_SUPERUSER_EMAIL": "admin@example.com",
            "DJANGO_SUPERUSER_NAME": "Administrador BidXchange",
            "DJANGO_SUPERUSER_PASSWORD": "Temporary-Test-Password-123!",
        }

        with patch.dict("os.environ", environment, clear=False):
            call_command("ensure_superuser")

        admin = get_user_model().objects.get(email="admin@example.com")
        self.assertEqual(admin.full_name, "Administrador BidXchange")
        self.assertTrue(admin.is_staff)
        self.assertTrue(admin.is_superuser)
        self.assertEqual(admin.account_type, get_user_model().AccountType.ADMIN)
        self.assertTrue(admin.check_password("Temporary-Test-Password-123!"))
        self.assertNotEqual(admin.password, "Temporary-Test-Password-123!")


class SeedDemoDataCommandTests(TestCase):
    def test_command_creates_a_complete_demo_scenario(self):
        call_command("seed_demo_data", password="Test-Demo-Password-2026!")

        user_model = get_user_model()
        institution_owner = user_model.objects.get(
            email="ana.souza@colegio-horizonte.demo"
        )
        self.assertTrue(institution_owner.check_password("Test-Demo-Password-2026!"))
        self.assertEqual(Organization.objects.count(), 3)
        self.assertEqual(
            Category.objects.filter(
                slug__in=("tecnologia", "mobiliario-escolar")
            ).count(),
            2,
        )
        self.assertEqual(Quote.objects.count(), 2)
        self.assertEqual(Proposal.objects.count(), 2)
        self.assertEqual(Conversation.objects.count(), 1)
        self.assertEqual(Message.objects.count(), 2)

    def test_command_is_idempotent_and_preserves_existing_passwords(self):
        call_command("seed_demo_data", password="First-Demo-Password-2026!")
        counts_before = {
            model: model.objects.count()
            for model in (
                get_user_model(),
                Organization,
                OrganizationMembership,
                Category,
                Quote,
                Proposal,
                Conversation,
                Message,
            )
        }

        call_command("seed_demo_data", password="Different-Password-2026!")

        for model, count in counts_before.items():
            self.assertEqual(model.objects.count(), count)
        institution_owner = get_user_model().objects.get(
            email="ana.souza@colegio-horizonte.demo"
        )
        self.assertTrue(institution_owner.check_password("First-Demo-Password-2026!"))
        self.assertFalse(institution_owner.check_password("Different-Password-2026!"))
