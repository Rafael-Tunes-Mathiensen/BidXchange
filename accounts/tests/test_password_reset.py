"""Exercite o link real da outbox até a troca da senha, sem SMTP externo."""

import re
from datetime import datetime, timedelta
from unittest.mock import patch
from urllib.parse import urlsplit

from django.contrib.auth import get_user_model
from django.core import mail
from django.test import Client, TestCase, override_settings
from django.urls import reverse


@override_settings(
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    PASSWORD_RESET_TIMEOUT=60,
)
class PasswordResetFlowTests(TestCase):
    old_password = "Senha-Anterior-Segura-2026!"
    new_password = "Nova-Senha-Segura-2026!"

    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user(
            email="reset-flow@example.com",
            full_name="Conta Recuperação",
            password=cls.old_password,
        )
        cls.other_user = get_user_model().objects.create_user(
            email="other-reset@example.com", full_name="Outra Conta"
        )

    def request_reset(self):
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(
                reverse("accounts:password-reset"), {"email": self.user.email}
            )
        self.assertRedirects(response, reverse("accounts:password-reset-done"))
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [self.user.email])
        match = re.search(
            r"https?://[^\s<>]+/conta/redefinir/[^\s<>]+", mail.outbox[0].body
        )
        self.assertIsNotNone(match, mail.outbox[0].body)
        return urlsplit(match.group()).path

    def open_reset_form(self, url):
        response = self.client.get(url, follow=True)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["validlink"])
        self.assertTemplateUsed(
            response, "accounts/registration/password_reset_confirm.html"
        )
        return response.request["PATH_INFO"]

    def reset_payload(self):
        return {"new_password1": self.new_password, "new_password2": self.new_password}

    def test_email_link_changes_only_its_user_password(self):
        other_hash = self.other_user.password
        form_url = self.open_reset_form(self.request_reset())

        response = self.client.post(form_url, self.reset_payload())

        self.assertRedirects(response, reverse("accounts:password-reset-complete"))
        self.user.refresh_from_db()
        self.other_user.refresh_from_db()
        self.assertTrue(self.user.check_password(self.new_password))
        self.assertFalse(self.user.check_password(self.old_password))
        self.assertEqual(self.other_user.password, other_hash)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_opening_link_does_not_change_password(self):
        password_hash = self.user.password

        self.open_reset_form(self.request_reset())

        self.user.refresh_from_db()
        self.assertEqual(self.user.password, password_hash)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_invalid_new_password_preserves_hash_and_allows_retry(self):
        password_hash = self.user.password
        form_url = self.open_reset_form(self.request_reset())

        for password in ("curta", "123456789012"):
            with self.subTest(password=password):
                response = self.client.post(
                    form_url, {"new_password1": password, "new_password2": password}
                )
                self.assertEqual(response.status_code, 200)
                self.assertTrue(response.context["form"].errors["new_password2"])
                self.user.refresh_from_db()
                self.assertEqual(self.user.password, password_hash)
        self.assertRedirects(
            self.client.post(form_url, self.reset_payload()),
            reverse("accounts:password-reset-complete"),
        )

    def test_expired_email_link_cannot_change_password(self):
        issued_at = datetime(2026, 11, 24, 12)
        clock = "django.contrib.auth.tokens.PasswordResetTokenGenerator._now"
        with patch(clock, return_value=issued_at):
            url = self.request_reset()
        with patch(clock, return_value=issued_at + timedelta(seconds=61)):
            response = self.client.get(url)
            self.assertFalse(response.context["validlink"])
            denied = self.client.post(url, self.reset_payload())
            self.assertFalse(denied.context["validlink"])
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(self.old_password))

    def test_tampered_token_and_unknown_user_are_rejected(self):
        url = self.request_reset()
        segments = url.rstrip("/").split("/")
        token = segments[-1]
        replacement = "a" if token[-1] != "a" else "b"
        tampered = "/".join([*segments[:-1], token[:-1] + replacement]) + "/"
        unknown_user = "/".join([*segments[:-2], "invalid-user", token]) + "/"

        for invalid_url in (tampered, unknown_user):
            with self.subTest(url=invalid_url):
                client = Client()
                response = client.post(invalid_url, self.reset_payload())
                self.assertEqual(response.status_code, 200)
                self.assertFalse(response.context["validlink"])
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(self.old_password))

    def test_consumed_link_cannot_be_reused_in_another_session(self):
        url = self.request_reset()
        form_url = self.open_reset_form(url)
        self.assertRedirects(
            self.client.post(form_url, self.reset_payload()),
            reverse("accounts:password-reset-complete"),
        )
        self.user.refresh_from_db()
        password_hash = self.user.password

        response = Client().post(url, self.reset_payload())

        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.context["validlink"])
        self.user.refresh_from_db()
        self.assertEqual(self.user.password, password_hash)

    def test_inactive_user_gets_neutral_response_without_email(self):
        self.user.is_active = False
        self.user.save(update_fields=["is_active"])

        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post(
                reverse("accounts:password-reset"), {"email": self.user.email}
            )

        self.assertRedirects(response, reverse("accounts:password-reset-done"))
        self.assertEqual(mail.outbox, [])
        self.user.refresh_from_db()
        self.assertFalse(self.user.is_active)
        self.assertTrue(self.user.check_password(self.old_password))
