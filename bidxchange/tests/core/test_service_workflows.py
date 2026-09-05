from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase

from accounts.models import Organization
from bidxchange.models import SupportRequest
from bidxchange.services.core import create_support_request
from bidxchange.services.profile import update_organization_profile


class CoreServiceTransactionTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            email="services@example.com", full_name="Responsável"
        )

    def test_support_request_is_rolled_back_when_audit_fails(self):
        with (
            patch("bidxchange.services.core.record_audit", side_effect=RuntimeError),
            self.assertRaises(RuntimeError),
        ):
            create_support_request(
                requester=self.user,
                validated_data={
                    "subject": "Ajuda com a cotação",
                    "description": "Não consegui concluir a cotação.",
                    "response_email": self.user.email,
                },
            )

        self.assertFalse(SupportRequest.objects.exists())

    def test_profile_changes_are_rolled_back_when_audit_fails(self):
        organization = Organization.objects.create(
            kind=Organization.Kind.INSTITUTION,
            legal_name="Instituição original",
            trade_name="Original",
            cnpj="12345678000191",
            email="original@example.com",
            phone="+5511999999999",
            address="Endereço original",
        )
        with (
            patch("bidxchange.services.profile.record_audit", side_effect=RuntimeError),
            self.assertRaises(RuntimeError),
        ):
            update_organization_profile(
                organization=organization,
                actor=self.user,
                validated_data={
                    "legal_name": "Instituição alterada",
                    "trade_name": "Alterada",
                    "email": "novo@example.com",
                    "phone": "+5511988888888",
                    "address": "Endereço alterado",
                },
            )

        organization.refresh_from_db()
        self.assertEqual(organization.legal_name, "Instituição original")
        self.assertEqual(organization.trade_name, "Original")
        self.assertEqual(organization.email, "original@example.com")
        self.assertEqual(organization.address, "Endereço original")
