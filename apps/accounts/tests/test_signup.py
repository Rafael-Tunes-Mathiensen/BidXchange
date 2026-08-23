import re

from django.contrib.auth import get_user_model
from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse

from apps.accounts.forms import OrganizationSignupForm
from apps.accounts.models import Organization, OrganizationMembership


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class SignupFlowTests(TestCase):
    def test_signup_form_focuses_full_name_for_both_organization_types(self):
        for organization_kind in (
            Organization.Kind.INSTITUTION,
            Organization.Kind.SUPPLIER,
        ):
            form = OrganizationSignupForm(organization_kind=organization_kind)
            self.assertTrue(form.fields["full_name"].widget.attrs["autofocus"])
            self.assertNotIn("autofocus", form.fields["email"].widget.attrs)

    def test_institution_signup_creates_inactive_owner_and_confirms_email(self):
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

        self.assertRedirects(response, reverse("accounts:email-verification-sent"))
        user = get_user_model().objects.get(email="ana@example.com")
        organization = Organization.objects.get(cnpj="04252011000110")
        membership = OrganizationMembership.objects.get(
            user=user,
            organization=organization,
        )
        self.assertEqual(membership.role, OrganizationMembership.Role.OWNER)
        self.assertEqual(organization.kind, Organization.Kind.INSTITUTION)
        self.assertEqual(user.full_name, "Ana Martins")
        self.assertFalse(user.is_active)
        self.assertIsNone(user.email_verified_at)
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertEqual(len(mail.outbox), 1)
        self.assertTrue(mail.outbox[0].alternatives)

        confirmation_path = re.search(
            r"http://testserver(/conta/confirmar-email/[^\s]+/)",
            mail.outbox[0].body,
        ).group(1)
        self.assertEqual(self.client.get(confirmation_path).status_code, 200)
        confirmation_response = self.client.post(confirmation_path)

        self.assertRedirects(confirmation_response, reverse("dashboard:index"))
        user.refresh_from_db()
        self.assertTrue(user.is_active)
        self.assertIsNotNone(user.email_verified_at)
        self.assertEqual(str(self.client.session["_auth_user_id"]), str(user.pk))
        self.assertEqual(self.client.post(confirmation_path).status_code, 400)

    def test_verification_resend_does_not_reveal_unknown_email(self):
        response = self.client.post(
            reverse("accounts:email-verification-resend"),
            {"email": "desconhecido@example.com"},
            follow=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Se houver uma confirmacao pendente")
        self.assertEqual(len(mail.outbox), 0)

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
