from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse


@override_settings(LOGIN_RATE_LIMIT=2, LOGIN_RATE_WINDOW=300)
class LoginRateLimitTests(TestCase):
    def setUp(self):
        cache.clear()
        self.url = reverse("accounts:login")
        self.user = get_user_model().objects.create_user(
            email="login@example.com",
            full_name="Login Seguro",
            password="correct-password",
        )

    def tearDown(self):
        cache.clear()

    def test_repeated_failures_are_temporarily_limited(self):
        credentials = {"username": self.user.email, "password": "wrong-password"}

        self.client.post(self.url, credentials)
        self.client.post(self.url, credentials)
        response = self.client.post(
            self.url,
            {"username": self.user.email, "password": "correct-password"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "aguarde alguns minutos")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_successful_login_clears_previous_failures(self):
        self.client.post(
            self.url,
            {"username": self.user.email, "password": "wrong-password"},
        )
        response = self.client.post(
            self.url,
            {"username": self.user.email, "password": "correct-password"},
        )

        self.assertEqual(response.status_code, 302)
        self.client.logout()
        response = self.client.post(
            self.url,
            {"username": self.user.email, "password": "correct-password"},
        )
        self.assertEqual(response.status_code, 302)
