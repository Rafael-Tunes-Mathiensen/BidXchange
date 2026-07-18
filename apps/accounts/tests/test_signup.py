from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import Organization, OrganizationMembership


class SignupFlowTests(TestCase):
    def test_institution_signup_creates_owner_and_logs_user_in(self):
        response = self.client.post(
            reverse("accounts:signup-institution"),
            {
                "full_name": "Ana Martins",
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
        user = get_user_model().objects.get(email="ana@example.com")
        organization = Organization.objects.get(cnpj="04252011000110")
        membership = OrganizationMembership.objects.get(
            user=user,
            organization=organization,
        )
        self.assertEqual(membership.role, OrganizationMembership.Role.OWNER)
        self.assertEqual(organization.kind, Organization.Kind.INSTITUTION)
        self.assertEqual(user.full_name, "Ana Martins")
        self.assertEqual(str(self.client.session["_auth_user_id"]), str(user.pk))

    def test_user_can_log_in_with_email(self):
        user = get_user_model().objects.create_user(
            email="responsavel@example.com",
            full_name="Responsavel Teste",
            password="Senha-Segura-Login-2026!",
        )

        response = self.client.post(
            reverse("accounts:login"),
            {
                "username": "responsavel@example.com",
                "password": "Senha-Segura-Login-2026!",
            },
        )

        self.assertRedirects(response, reverse("dashboard:index"))
        self.assertEqual(str(self.client.session["_auth_user_id"]), str(user.pk))
