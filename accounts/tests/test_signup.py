import re
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.forms import OrganizationSignupForm
from accounts.models import (
    EmailVerificationToken,
    Organization,
    OrganizationMembership,
)
from accounts.services.tokens import digest_token
from accounts.tests.mixins import ImmediateEmailDeliveryMixin
from bidxchange.models import AuditEvent


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class SignupFlowTests(ImmediateEmailDeliveryMixin, TestCase):
    @staticmethod
    def signup_data(*, email, cnpj="04.252.011/0001-10"):
        return {
            "full_name": "Ana Martins",
            "email": email,
            "legal_name": "Escola Cadastro Ltda",
            "trade_name": "Escola Cadastro",
            "cnpj": cnpj,
            "phone": "+5511999999999",
            "postal_code": "01001-000",
            "street": "Praça da Sé",
            "number": "10",
            "complement": "",
            "district": "Sé",
            "city": "São Paulo",
            "state": "SP",
            "password1": "Senha-Segura-Cadastro-2026!",
            "password2": "Senha-Segura-Cadastro-2026!",
            "terms_accepted": "on",
        }

    def test_signup_form_focuses_full_name_for_both_organization_types(self):
        for organization_kind in (
            Organization.Kind.INSTITUTION,
            Organization.Kind.SUPPLIER,
        ):
            form = OrganizationSignupForm(organization_kind=organization_kind)
            self.assertTrue(form.fields["full_name"].widget.attrs["autofocus"])
            self.assertNotIn("autofocus", form.fields["email"].widget.attrs)

    def test_signup_hides_redundant_password_confirmation_help(self):
        response = self.client.get(reverse("accounts:signup-institution"))

        self.assertEqual(response.context["form"].fields["password2"].help_text, "")
        self.assertNotContains(response, 'id="id_password2_helptext"')
        self.assertNotContains(
            response,
            "Informe a mesma senha informada anteriormente, para verificação.",
        )

    def test_institution_signup_creates_inactive_owner_and_confirms_email(self):
        response = self.client.post(
            reverse("accounts:signup-institution"),
            {
                "full_name": "Ana Martins",
                "email": "ana@example.com",
                "legal_name": "Escola Cadastro Ltda",
                "trade_name": "Escola Cadastro",
                "cnpj": "04.252.011/0001-10",
                "phone": "+5511999999999",
                "postal_code": "01001-000",
                "street": "Praça da Sé",
                "number": "10",
                "complement": "",
                "district": "Sé",
                "city": "São Paulo",
                "state": "SP",
                "password1": "Senha-Segura-Cadastro-2026!",
                "password2": "Senha-Segura-Cadastro-2026!",
                "terms_accepted": "on",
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
        self.assertEqual(organization.phone, "+5511999999999")
        self.assertEqual(user.full_name, "Ana Martins")
        self.assertFalse(user.is_active)
        self.assertIsNone(user.email_verified_at)
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertEqual(len(mail.outbox), 1)
        self.assertTrue(mail.outbox[0].alternatives)
        audit_event = AuditEvent.objects.get(action="account.created", actor=user)
        self.assertEqual(
            audit_event.metadata["legal_acceptance"],
            {
                "accepted": True,
                "terms_version": "2026-08-23",
                "privacy_version": "2026-08-23",
            },
        )

        confirmation_path = re.search(
            r"http://testserver(/conta/confirmar-email/[^\s]+/)",
            mail.outbox[0].body,
        ).group(1)
        self.assertEqual(self.client.get(confirmation_path).status_code, 200)
        confirmation_response = self.client.post(confirmation_path)

        self.assertRedirects(confirmation_response, reverse("institution:dashboard"))
        user.refresh_from_db()
        self.assertTrue(user.is_active)
        self.assertIsNotNone(user.email_verified_at)
        self.assertEqual(str(self.client.session["_auth_user_id"]), str(user.pk))
        self.assertEqual(self.client.post(confirmation_path).status_code, 400)

    def test_signup_requires_explicit_legal_acceptance(self):
        response = self.client.post(
            reverse("accounts:signup-supplier"),
            {
                "full_name": "Carlos Souza",
                "email": "carlos@example.com",
                "legal_name": "Fornecedor Sem Aceite Ltda",
                "trade_name": "Fornecedor Sem Aceite",
                "cnpj": "04.252.011/0001-10",
                "phone": "+5511999999999",
                "postal_code": "01001-000",
                "street": "Praça da Sé",
                "number": "10",
                "complement": "",
                "district": "Sé",
                "city": "São Paulo",
                "state": "SP",
                "password1": "Senha-Segura-Cadastro-2026!",
                "password2": "Senha-Segura-Cadastro-2026!",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Você precisa aceitar os Termos de Uso")
        self.assertFalse(
            get_user_model().objects.filter(email="carlos@example.com").exists()
        )

    def test_ajax_signup_returns_field_errors_as_json(self):
        response = self.client.post(
            reverse("accounts:signup-institution"),
            {
                "full_name": "Ana Martins",
                "email": "email-invalido",
                "legal_name": "Escola Cadastro Ltda",
                "cnpj": "00.000.000/0000-00",
                "phone": "+5511999999999",
                "postal_code": "01001-000",
                "street": "Praça da Sé",
                "number": "10",
                "complement": "",
                "district": "Sé",
                "city": "São Paulo",
                "state": "SP",
                "password1": "Senha-Segura-Cadastro-2026!",
                "password2": "Senha-Segura-Cadastro-2026!",
                "terms_accepted": "on",
            },
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )

        self.assertEqual(response.status_code, 422)
        payload = response.json()
        self.assertIn("email", payload["errors"])
        self.assertIn("cnpj", payload["errors"])
        self.assertEqual(payload["non_field_errors"], [])

    def test_ajax_signup_returns_redirect_after_server_validation(self):
        response = self.client.post(
            reverse("accounts:signup-supplier"),
            {
                "full_name": "Beatriz Lima",
                "email": "beatriz.ajax@example.com",
                "legal_name": "Fornecedor AJAX Ltda",
                "trade_name": "Fornecedor AJAX",
                "cnpj": "04.252.011/0001-10",
                "phone": "+5511999999999",
                "postal_code": "01001-000",
                "street": "Praça da Sé",
                "number": "10",
                "complement": "",
                "district": "Sé",
                "city": "São Paulo",
                "state": "SP",
                "has_other_supplier_category": "on",
                "other_supplier_category": "Instrumentos musicais",
                "password1": "Senha-Segura-Cadastro-2026!",
                "password2": "Senha-Segura-Cadastro-2026!",
                "terms_accepted": "on",
            },
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(
            response.json()["redirect_url"],
            reverse("accounts:email-verification-sent"),
        )
        self.assertTrue(
            get_user_model().objects.filter(email="beatriz.ajax@example.com").exists()
        )

    def test_pending_email_signup_redirects_to_verification_page(self):
        user = get_user_model().objects.create_user(
            email="pendente@example.com",
            full_name="Conta Pendente",
            is_active=False,
        )

        response = self.client.post(
            reverse("accounts:signup-institution"),
            self.signup_data(email=user.email),
            follow=True,
        )

        self.assertRedirects(response, reverse("accounts:email-verification-sent"))
        self.assertContains(response, OrganizationSignupForm.PENDING_EMAIL_MESSAGE)
        self.assertEqual(get_user_model().objects.filter(email=user.email).count(), 1)
        self.assertFalse(Organization.objects.exists())
        self.assertEqual(len(mail.outbox), 0)

    def test_ajax_pending_email_signup_returns_verification_redirect(self):
        user = get_user_model().objects.create_user(
            email="pendente.ajax@example.com",
            full_name="Conta Pendente AJAX",
            is_active=False,
        )

        response = self.client.post(
            reverse("accounts:signup-supplier"),
            self.signup_data(email=user.email),
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json()["redirect_url"],
            reverse("accounts:email-verification-sent"),
        )
        redirected = self.client.get(response.json()["redirect_url"])
        self.assertContains(
            redirected,
            OrganizationSignupForm.PENDING_EMAIL_MESSAGE,
        )
        self.assertEqual(get_user_model().objects.filter(email=user.email).count(), 1)
        self.assertFalse(Organization.objects.exists())

    def test_confirmed_email_signup_keeps_existing_email_error(self):
        user = get_user_model().objects.create_user(
            email="confirmada@example.com",
            full_name="Conta Confirmada",
            email_verified_at=timezone.now(),
        )

        response = self.client.post(
            reverse("accounts:signup-institution"),
            self.signup_data(email=user.email),
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )

        self.assertEqual(response.status_code, 422)
        self.assertEqual(
            response.json()["errors"]["email"],
            ["Este e-mail já está cadastrado."],
        )
        self.assertNotIn("redirect_url", response.json())
        self.assertEqual(get_user_model().objects.filter(email=user.email).count(), 1)
        self.assertFalse(Organization.objects.exists())

    def test_suspended_email_signup_does_not_redirect_or_reactivate(self):
        user = get_user_model().objects.create_user(
            email="suspensa-cadastro@example.com",
            full_name="Conta Suspensa",
            is_active=False,
            email_verified_at=timezone.now(),
        )

        response = self.client.post(
            reverse("accounts:signup-supplier"),
            self.signup_data(email=user.email),
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Este e-mail já está cadastrado.")
        self.assertEqual(get_user_model().objects.filter(email=user.email).count(), 1)
        self.assertFalse(Organization.objects.exists())
        user.refresh_from_db()
        self.assertFalse(user.is_active)

    def test_signup_page_groups_fields_and_links_legal_documents(self):
        response = self.client.get(reverse("accounts:signup-institution"))

        self.assertContains(response, "Responsável")
        self.assertContains(response, "Organização")
        self.assertContains(response, "Acesso")
        self.assertContains(response, reverse("core:terms"))
        self.assertContains(response, reverse("core:privacy"))
        self.assertContains(response, "data-signup-alert")
        self.assertContains(response, 'data-field-feedback-container="id_email"')

    def test_signup_fields_render_limits_and_mask_contract(self):
        response = self.client.get(reverse("accounts:signup-institution"))
        form = response.context["form"]
        expected_max_lengths = {
            "full_name": get_user_model()._meta.get_field("full_name").max_length,
            "email": 100,
            "legal_name": Organization._meta.get_field("legal_name").max_length,
            "trade_name": Organization._meta.get_field("trade_name").max_length,
            "cnpj": 18,
            "phone": Organization._meta.get_field("phone").max_length,
            "postal_code": 9,
            "street": 150,
            "number": 20,
            "complement": 100,
            "district": 100,
            "city": 100,
        }

        self.assertEqual(get_user_model()._meta.get_field("email").max_length, 100)
        self.assertEqual(Organization._meta.get_field("email").max_length, 100)
        self.assertEqual(Organization._meta.get_field("address").max_length, 600)
        self.assertContains(response, 'placeholder="01001-000"')
        for field_name, max_length in expected_max_lengths.items():
            with self.subTest(field=field_name):
                self.assertEqual(
                    form.fields[field_name].widget.attrs["maxlength"], str(max_length)
                )
                self.assertContains(response, f'maxlength="{max_length}"')

        self.assertNotIn("placeholder", form.fields["cnpj"].widget.attrs)
        self.assertContains(response, 'data-input-mask="cnpj"')
        self.assertNotIn("placeholder", form.fields["phone"].widget.attrs)
        self.assertContains(response, 'data-country-phone="true"')
        self.assertContains(response, "intlTelInput.min.css")
        self.assertContains(response, "intlTelInputWithUtils.min.js")
        self.assertEqual(form.fields["password1"].help_text, "")
        self.assertNotContains(response, 'id="id_password1_helptext"')
        self.assertNotContains(response, 'aria-describedby="id_password1_helptext"')

    def test_signup_keeps_sections_visible_and_password_errors_conditional(self):
        for route in ("signup-institution", "signup-supplier"):
            with self.subTest(route=route):
                response = self.client.get(reverse(f"accounts:{route}"))
                # Sem JavaScript, todas as etapas permanecem visíveis; somente o
                # fornecedor recebe a etapa de categorias.
                self.assertNotContains(response, 'data-signup-step="confirm" hidden')
                self.assertEqual(
                    "data-signup-next" in response.content.decode(),
                    route == "signup-supplier",
                )
                self.assertNotContains(response, "signup-wizard.css")
                self.assertContains(response, "Endereço da organização")
                self.assertNotContains(response, 'data-field-error-for="id_password1"')
        data = self.signup_data(email="password-feedback@example.com")
        data["password1"] = data["password2"] = "curta"
        response = self.client.post(reverse("accounts:signup-institution"), data)
        self.assertContains(response, 'data-field-error-for="id_password2"')
        self.assertContains(response, '<ul class="field-error mb-0 ps-3 d-grid gap-1">')
        self.assertNotContains(response, 'id="id_password1_helptext"')

    def test_signup_validation_feedback_is_rendered_below_its_field_row(self):
        response = self.client.post(
            reverse("accounts:signup-institution"),
            {
                "full_name": "Ana Martins",
                "email": "ana-layout@example.com",
                "legal_name": "Escola Layout Ltda",
                "trade_name": "Escola Layout",
                "cnpj": "00.000.000/0000-00",
                "phone": "+5511999999999",
                "postal_code": "01001-000",
                "street": "Praça da Sé",
                "number": "10",
                "complement": "",
                "district": "Sé",
                "city": "São Paulo",
                "state": "SP",
                "password1": "Senha-Segura-Layout-2026!",
                "password2": "Senha-Diferente-Layout-2026!",
                "terms_accepted": "on",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'class="form-field-row__feedback"')
        self.assertContains(response, 'class="form-field-row__feedback-cell"')
        self.assertContains(response, 'data-field-error-for="id_cnpj"')
        self.assertContains(response, 'data-field-error-for="id_password2"')
        self.assertContains(
            response,
            'aria-describedby="id_password2_error"',
        )

    def test_verification_resend_does_not_reveal_unknown_email(self):
        response = self.client.post(
            reverse("accounts:email-verification-resend"),
            {"email": "desconhecido@example.com"},
            follow=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Se houver uma confirmação pendente")
        self.assertEqual(len(mail.outbox), 0)

    def test_verification_resend_does_not_reactivate_suspended_account(self):
        user = get_user_model().objects.create_user(
            email="suspenso@example.com",
            full_name="Conta Suspensa",
            is_active=False,
            email_verified_at=timezone.now(),
        )
        EmailVerificationToken.objects.create(
            user=user,
            token_hash=digest_token("stale-confirmation-token"),
            expires_at=timezone.now() + timedelta(hours=1),
        )

        response = self.client.post(
            reverse("accounts:email-verification-resend"),
            {"email": user.email},
            follow=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Se houver uma confirmação pendente")
        self.assertEqual(len(mail.outbox), 0)
        user.refresh_from_db()
        self.assertFalse(user.is_active)

    def test_user_can_log_in_with_email(self):
        user = get_user_model().objects.create_user(
            email="responsavel@example.com",
            full_name="Responsável Teste",
            password="Senha-Segura-Login-2026!",
        )

        response = self.client.post(
            reverse("accounts:login"),
            {
                "username": "responsavel@example.com",
                "password": "Senha-Segura-Login-2026!",
            },
        )

        self.assertRedirects(response, reverse("core:workspace-unavailable"))
        self.assertEqual(str(self.client.session["_auth_user_id"]), str(user.pk))

    def test_authenticated_user_without_organization_can_open_signup_forms(self):
        user = get_user_model().objects.create_user(
            email="sem-organizacao-cadastro@example.com",
            full_name="Cadastro sem Organização",
        )
        self.client.force_login(user)

        institution = self.client.get(reverse("accounts:signup-institution"))
        supplier = self.client.get(reverse("accounts:signup-supplier"))

        self.assertEqual(institution.status_code, 200)
        self.assertEqual(supplier.status_code, 200)
        self.assertContains(institution, "Instituição")
        self.assertContains(supplier, "Fornecedor")
