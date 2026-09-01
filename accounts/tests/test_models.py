import uuid
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management import CommandError, call_command
from django.db import IntegrityError, transaction
from django.test import TestCase

from accounts.models import Organization, OrganizationMembership


class UserModelTests(TestCase):
    def test_organization_requires_an_e164_phone_number(self):
        organization = Organization(
            kind=Organization.Kind.INSTITUTION,
            legal_name="Escola Teste",
            cnpj="12345678000190",
            email="escola@example.com",
            phone="",
            address="Rua de Teste, 1",
        )

        with self.assertRaises(ValidationError):
            organization.full_clean()

        self.assertEqual(Organization._meta.get_field("phone").max_length, 16)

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
        self.assertTrue(admin.check_password("Temporary-Test-Password-123!"))
        self.assertNotEqual(admin.password, "Temporary-Test-Password-123!")

    def test_bootstrap_removes_legacy_organization_relationships_from_admin(self):
        admin = get_user_model().objects.create_superuser(
            email="admin@bidxchange.local",
            full_name="Administrador de Testes",
            password="BidXchange-Teste-2026!",
        )
        legacy_organization = Organization.objects.create(
            kind=Organization.Kind.INSTITUTION,
            legal_name="Escola de Testes BidXchange",
            cnpj="00000000000191",
            email=admin.email,
            address="Ambiente de testes, 1",
        )
        OrganizationMembership.objects.create(
            organization=legacy_organization,
            user=admin,
            role=OrganizationMembership.Role.OWNER,
        )

        with self.settings(DEBUG=True):
            call_command(
                "bootstrap_test_account",
                email=admin.email,
                password="BidXchange-Teste-2026!",
                etec_password="Etec-Teste-2026!",
                nestle_password="Nestle-Teste-2026!",
            )

        self.assertFalse(OrganizationMembership.objects.filter(user=admin).exists())
        self.assertFalse(
            Organization.objects.filter(pk=legacy_organization.pk).exists()
        )

    def test_bootstrap_test_account_is_blocked_outside_development(self):
        with self.settings(DEBUG=False):
            with self.assertRaisesRegex(
                CommandError, "só podem ser criadas com DEBUG=True"
            ):
                call_command(
                    "bootstrap_test_account",
                    email="admin@example.com",
                    password="Temporary-Test-Password-123!",
                    etec_password="Temporary-Etec-Password-123!",
                    nestle_password="Temporary-Nestle-Password-123!",
                )
