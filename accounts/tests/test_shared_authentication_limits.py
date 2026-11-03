import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from io import StringIO
from threading import Barrier
from unittest.mock import patch

from django.conf import settings
from django.core.management import call_command
from django.db import OperationalError, connection, connections
from django.test import TestCase, TransactionTestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.dtos import LoginAttemptDTO
from accounts.models import AuthenticationRateLimit
from accounts.services.authentication import (
    clear_login_failures,
    consume_login_attempt,
    consume_password_reset_attempt,
)


@override_settings(LOGIN_RATE_LIMIT=2, LOGIN_RATE_WINDOW=300)
class SharedAuthenticationLimitTests(TestCase):
    def setUp(self):
        self.attempt = LoginAttemptDTO("limit@example.com", "127.0.0.1")

    def test_fixed_window_is_not_extended_and_reopens_at_expiry(self):
        for consume in (
            lambda: consume_login_attempt(self.attempt),
            lambda: consume_password_reset_attempt(self.attempt.email),
        ):
            with self.subTest(consume=consume):
                AuthenticationRateLimit.objects.all().delete()
                with override_settings(PASSWORD_RESET_RATE_LIMIT=2):
                    self.assertFalse(consume())
                    counter = AuthenticationRateLimit.objects.get()
                    expiry = counter.expires_at
                    self.assertFalse(consume())
                    self.assertTrue(consume())
                    counter.refresh_from_db()
                    self.assertEqual(counter.attempts, 2)
                    self.assertEqual(counter.expires_at, expiry)
                    with patch(
                        "accounts.services.authentication.timezone.now",
                        return_value=expiry,
                    ):
                        self.assertFalse(consume())
                    counter.refresh_from_db()
                    self.assertEqual(counter.attempts, 1)
                    self.assertGreater(counter.expires_at, expiry)

    def test_email_normalization_and_independent_origins(self):
        self.assertFalse(consume_login_attempt(self.attempt))
        self.assertFalse(consume_login_attempt(self.attempt))
        self.assertTrue(consume_login_attempt(self.attempt))
        self.assertFalse(
            consume_login_attempt(LoginAttemptDTO(self.attempt.email, "127.0.0.2"))
        )
        with override_settings(PASSWORD_RESET_RATE_LIMIT=1):
            self.assertFalse(consume_password_reset_attempt(" LIMIT@example.com "))
            self.assertTrue(consume_password_reset_attempt("limit@example.com"))
        self.assertFalse(
            AuthenticationRateLimit.objects.filter(key__contains="@").exists()
        )

    def test_zero_settings_deny_attempts(self):
        for option in ("LOGIN_RATE_LIMIT", "LOGIN_RATE_WINDOW"):
            with self.subTest(option=option), override_settings(**{option: 0}):
                self.assertTrue(consume_login_attempt(self.attempt))

    def test_backend_failure_denies_login_without_authenticating(self):
        with (
            patch.object(
                AuthenticationRateLimit.objects,
                "select_for_update",
                side_effect=OperationalError(),
            ),
            patch("django.contrib.auth.forms.authenticate") as authenticate,
            self.assertLogs("accounts.services.authentication", level="ERROR"),
        ):
            response = self.client.post(
                reverse("accounts:login"),
                {"username": self.attempt.email, "password": "correct-password"},
            )
        authenticate.assert_not_called()
        self.assertContains(response, "aguarde alguns minutos")
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_backend_failure_keeps_password_reset_response_neutral(self):
        with (
            patch.object(
                AuthenticationRateLimit.objects,
                "select_for_update",
                side_effect=OperationalError(),
            ),
            patch("django.contrib.auth.forms.PasswordResetForm.save") as send,
            self.assertLogs("accounts.services.authentication", level="ERROR"),
        ):
            for email in (self.attempt.email, "unknown@example.com"):
                response = self.client.post(
                    reverse("accounts:password-reset"), {"email": email}
                )
                self.assertRedirects(response, reverse("accounts:password-reset-done"))
        send.assert_not_called()

    def test_clear_failure_preserves_reserved_attempt(self):
        self.assertFalse(consume_login_attempt(self.attempt))
        with (
            patch.object(
                AuthenticationRateLimit.objects,
                "filter",
                side_effect=OperationalError(),
            ),
            self.assertLogs("accounts.services.authentication", level="ERROR"),
        ):
            clear_login_failures(self.attempt)
        self.assertEqual(AuthenticationRateLimit.objects.get().attempts, 1)

    def test_cleanup_preserves_active_window(self):
        self.assertFalse(consume_login_attempt(self.attempt))
        AuthenticationRateLimit.objects.create(
            key="expired", expires_at=timezone.now() - timedelta(seconds=1)
        )
        call_command("clear_expired_authentication_limits", stdout=StringIO())
        self.assertEqual(AuthenticationRateLimit.objects.count(), 1)
        self.assertTrue(
            AuthenticationRateLimit.objects.filter(
                key=self.attempt.rate_limit_key
            ).exists()
        )


@override_settings(LOGIN_RATE_LIMIT=5, PASSWORD_RESET_RATE_LIMIT=5)
class ConcurrentAuthenticationLimitTests(TransactionTestCase):
    def test_concurrent_requests_share_exactly_five_slots(self):
        for kind in ("login", "reset"):
            with self.subTest(kind=kind):
                AuthenticationRateLimit.objects.all().delete()
                barrier = Barrier(12)

                def consume(_, barrier=barrier, kind=kind):
                    try:
                        barrier.wait(timeout=15)
                        if kind == "login":
                            return consume_login_attempt(
                                LoginAttemptDTO("parallel@example.com", "127.0.0.1")
                            )
                        return consume_password_reset_attempt("parallel@example.com")
                    finally:
                        connections.close_all()

                with ThreadPoolExecutor(max_workers=12) as workers:
                    results = list(workers.map(consume, range(12)))
                self.assertEqual(results.count(False), 5)
                self.assertEqual(AuthenticationRateLimit.objects.get().attempts, 5)

    def test_two_independent_processes_share_limit_across_restarts(self):
        code = """
import json, os, django
os.environ['DJANGO_SETTINGS_MODULE'] = 'config.settings'
django.setup()
from django.conf import settings
from django.db import connection
from accounts.dtos import LoginAttemptDTO
from accounts.services.authentication import (
    consume_login_attempt, consume_password_reset_attempt,
)
connection.settings_dict['NAME'] = os.environ['AUTH_TEST_DATABASE']
settings.LOGIN_RATE_LIMIT = settings.PASSWORD_RESET_RATE_LIMIT = 5
allowed = 0
for _ in range(5):
    if os.environ['AUTH_TEST_KIND'] == 'login':
        blocked = consume_login_attempt(
            LoginAttemptDTO('process@example.com', '127.0.0.1')
        )
    else:
        blocked = consume_password_reset_attempt('process@example.com')
    allowed += not blocked
print(json.dumps(allowed))
connection.close()
"""
        for kind in ("login", "reset"):
            with self.subTest(kind=kind):
                AuthenticationRateLimit.objects.all().delete()
                env = {
                    **os.environ,
                    "AUTH_TEST_DATABASE": connection.settings_dict["NAME"],
                    "AUTH_TEST_KIND": kind,
                }
                allowed = []
                for _ in range(2):
                    result = subprocess.run(
                        [sys.executable, "-c", code],
                        env=env,
                        capture_output=True,
                        text=True,
                        check=True,
                        timeout=30,
                        cwd=settings.BASE_DIR,
                    )
                    allowed.append(json.loads(result.stdout))
                self.assertEqual(allowed, [5, 0])
                self.assertEqual(AuthenticationRateLimit.objects.get().attempts, 5)
