from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import Organization, OrganizationMembership


class SignupFlowTests(TestCase):
    def test_institution_signup_creates_owner_and_logs_user_in(self):
        response = self.client.post(
            reverse("accounts:signup-institution"),
            {
                "username": "diretora",
                "first_name": "Ana",
                "last_name": "Martins",
                "email": "ana@example.com",
                "legal_name": "Escola Cadastro Ltda",
                "trade_name": "Escola Cadastro",
                "cnpj": "04.252.011/0001-10",
                "phone": "11999999999",
                "address": "Rua da Escola, 10",
                "password1": "Senha-Segura-Cadastro-2026!",
                "password2": "Senha-Segura-Cadastro-2026!",
            },
        )

        self.assertRedirects(response, reverse("dashboard:index"))
        user = get_user_model().objects.get(username="diretora")
        organization = Organization.objects.get(cnpj="04252011000110")
        membership = OrganizationMembership.objects.get(
            user=user,
            organization=organization,
        )
        self.assertEqual(membership.role, OrganizationMembership.Role.OWNER)
        self.assertEqual(organization.kind, Organization.Kind.INSTITUTION)
        self.assertEqual(str(self.client.session["_auth_user_id"]), str(user.pk))
