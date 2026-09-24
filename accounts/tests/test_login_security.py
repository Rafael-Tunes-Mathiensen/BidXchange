import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import RequestFactory, SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from accounts.dtos import LoginAttemptDTO, rate_limit_key
from accounts.services import authentication

TEST_REDIS_URL = "redis://127.0.0.1:6379/15"


class RateLimitNamespaceTests(SimpleTestCase):
    def test_preview_and_production_do_not_share_counters(self):
        with override_settings(AUTH_RATE_LIMIT_NAMESPACE="preview:branch.example.test"):
            preview_key = rate_limit_key("login:origin", "192.0.2.1")

        with override_settings(AUTH_RATE_LIMIT_NAMESPACE="production"):
            production_key = rate_limit_key("login:origin", "192.0.2.1")

        self.assertNotEqual(preview_key, production_key)


@override_settings(
    AUTH_RATE_LIMIT_REDIS_URL=TEST_REDIS_URL,
    LOGIN_RATE_LIMIT=2,
    LOGIN_ORIGIN_RATE_LIMIT=10,
    LOGIN_RATE_WINDOW=300,
)
class LoginRateLimitTests(TestCase):
    def setUp(self):
        authentication._client.cache_clear()
        authentication._client().flushdb()
        self.url = reverse("accounts:login")
        self.user = get_user_model().objects.create_user(
            email="login@example.com",
            full_name="Login Seguro",
            password="correct-password",
        )

    def tearDown(self):
        authentication._client().flushdb()
        authentication._client.cache_clear()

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

    def test_successful_login_clears_account_but_not_origin_limit(self):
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
        attempt = LoginAttemptDTO(email=self.user.email, remote_address="127.0.0.1")
        self.assertEqual(int(authentication._client().get(attempt.origin_key)), 3)

    def test_different_origins_share_the_account_limit(self):
        credentials = {"username": self.user.email, "password": "wrong-password"}
        self.client.post(self.url, credentials, REMOTE_ADDR="192.0.2.1")
        self.client.post(self.url, credentials, REMOTE_ADDR="192.0.2.2")
        response = self.client.post(
            self.url,
            {"username": self.user.email, "password": "correct-password"},
            REMOTE_ADDR="192.0.2.3",
        )
        self.assertContains(response, "aguarde alguns minutos")

    @override_settings(LOGIN_RATE_LIMIT=20, LOGIN_ORIGIN_RATE_LIMIT=2)
    def test_different_accounts_share_the_origin_limit(self):
        for email in ("a@example.com", "b@example.com"):
            self.client.post(self.url, {"username": email, "password": "wrong"})
        response = self.client.post(
            self.url,
            {"username": self.user.email, "password": "correct-password"},
        )
        self.assertContains(response, "aguarde alguns minutos")

    def test_block_ends_after_expiration(self):
        credentials = {"username": self.user.email, "password": "wrong-password"}
        self.client.post(self.url, credentials)
        self.client.post(self.url, credentials)
        attempt = LoginAttemptDTO(email=self.user.email, remote_address="127.0.0.1")
        self.assertGreater(authentication._client().ttl(attempt.account_key), 0)
        authentication._client().pexpire(attempt.account_key, 100)
        time.sleep(0.2)

        response = self.client.post(
            self.url,
            {"username": self.user.email, "password": "correct-password"},
        )
        self.assertEqual(response.status_code, 302)

    def test_two_processes_share_counters(self):
        attempt = LoginAttemptDTO(email=self.user.email, remote_address="192.0.2.4")
        self.assertFalse(authentication.consume_login_attempt(attempt))
        environment = os.environ.copy()
        environment["AUTH_RATE_LIMIT_REDIS_URL"] = settings.AUTH_RATE_LIMIT_REDIS_URL
        process = subprocess.run(
            [
                sys.executable,
                "-c",
                "import django; django.setup(); "
                "from accounts.dtos import LoginAttemptDTO; "
                "from accounts.services.authentication import consume_login_attempt; "
                "consume_login_attempt(LoginAttemptDTO("
                "'login@example.com', '192.0.2.4'))",
            ],
            env=environment,
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(process.returncode, 0, process.stderr)
        self.assertTrue(authentication.consume_login_attempt(attempt))

    @override_settings(LOGIN_RATE_LIMIT=100, LOGIN_ORIGIN_RATE_LIMIT=100)
    def test_simultaneous_requests_do_not_lose_counts(self):
        attempt = LoginAttemptDTO(
            email="parallel@example.com", remote_address="192.0.2.5"
        )
        with ThreadPoolExecutor(max_workers=12) as pool:
            list(pool.map(authentication.consume_login_attempt, [attempt] * 40))

        client = authentication._client()
        self.assertEqual(int(client.get(attempt.account_key)), 40)
        self.assertEqual(int(client.get(attempt.origin_key)), 40)
        self.assertGreater(client.ttl(attempt.account_key), 0)

    def test_spoofed_header_is_ignored_outside_vercel(self):
        request = RequestFactory().post(
            self.url,
            {"username": "first@example.com", "password": "wrong"},
            REMOTE_ADDR="192.0.2.10",
            HTTP_X_VERCEL_FORWARDED_FOR="198.51.100.99",
        )
        self.assertEqual(
            LoginAttemptDTO.from_request(request).remote_address, "192.0.2.10"
        )

        with override_settings(IS_VERCEL=True):
            self.assertEqual(
                LoginAttemptDTO.from_request(request).remote_address,
                "198.51.100.99",
            )

    def test_admin_login_is_not_exposed(self):
        self.assertEqual(self.client.get("/admin/login/").status_code, 404)
        response = self.client.post("/admin/login/", {"username": "x", "password": "y"})
        self.assertEqual(response.status_code, 404)
