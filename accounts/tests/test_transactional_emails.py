from django.contrib.auth import get_user_model
from django.core import mail
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse

from accounts.tests.mixins import ImmediateEmailDeliveryMixin


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class PasswordResetEmailTests(ImmediateEmailDeliveryMixin, TestCase):
    def setUp(self):
        super().setUp()
        cache.clear()
        self.user = get_user_model().objects.create_user(
            email="recuperacao@example.com",
            full_name="Conta Recuperação",
            password="Senha-Antiga-Segura-2026!",
        )

    def test_password_reset_sends_text_and_branded_html(self):
        response = self.client.post(
            reverse("accounts:password-reset"),
            {"email": self.user.email},
        )

        self.assertRedirects(response, reverse("accounts:password-reset-done"))
        self.assertEqual(len(mail.outbox), 1)
        message = mail.outbox[0]
        self.assertEqual(message.to, [self.user.email])
        self.assertIn("Redefina sua senha", message.subject)
        self.assertIn("/conta/redefinir/", message.body)
        self.assertTrue(
            any(
                alternative.mimetype == "text/html"
                for alternative in message.alternatives
            )
        )
        html_body = next(
            alternative.content
            for alternative in message.alternatives
            if alternative.mimetype == "text/html"
        )
        self.assertIn("BidXchange", html_body)
        self.assertIn("Redefinir minha senha", html_body)

    def test_password_reset_has_neutral_response_for_unknown_email(self):
        response = self.client.post(
            reverse("accounts:password-reset"),
            {"email": "nao-cadastrado@example.com"},
        )

        self.assertRedirects(response, reverse("accounts:password-reset-done"))
        self.assertEqual(len(mail.outbox), 0)

    @override_settings(PASSWORD_RESET_RATE_LIMIT=2, PASSWORD_RESET_RATE_WINDOW=300)
    def test_password_reset_limits_repeated_messages_for_same_email(self):
        for _ in range(3):
            response = self.client.post(
                reverse("accounts:password-reset"),
                {"email": self.user.email},
            )
            self.assertRedirects(response, reverse("accounts:password-reset-done"))

        self.assertEqual(len(mail.outbox), 2)
