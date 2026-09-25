from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

from django.test import SimpleTestCase

BASE_DIR = Path(__file__).resolve().parents[2]
SETTINGS_ENV_KEYS = {
    "AUTH_RATE_LIMIT_REDIS_URL",
    "DATABASE_URL",
    "DJANGO_ALLOWED_HOSTS",
    "DJANGO_CSRF_TRUSTED_ORIGINS",
    "DJANGO_ENV",
    "DJANGO_SECRET_KEY",
    "EMAIL_HOST_PASSWORD",
    "EMAIL_HOST_USER",
    "ENABLE_REALTIME",
    "PYTHON_DOTENV_DISABLED",
    "REDIS_URL",
    "VERCEL",
    "VERCEL_BRANCH_URL",
    "VERCEL_ENV",
    "VERCEL_URL",
}
SETTINGS_PROBE = """
import json
from config import settings

print(json.dumps({
    "allowed_hosts": settings.ALLOWED_HOSTS,
    "csrf_trusted_origins": getattr(settings, "CSRF_TRUSTED_ORIGINS", []),
    "debug": settings.DEBUG,
    "enable_realtime": settings.ENABLE_REALTIME,
    "environment": settings.ENVIRONMENT,
    "rate_limit_namespace": settings.AUTH_RATE_LIMIT_NAMESPACE,
    "rate_limit_uses_realtime_store": (
        settings.AUTH_RATE_LIMIT_REDIS_URL == settings.REDIS_URL
    ),
    "is_deployment": settings.IS_DEPLOYMENT,
}))
"""


class DeploymentSettingsTests(SimpleTestCase):
    def run_settings(self, **overrides: str) -> subprocess.CompletedProcess[str]:
        environment = os.environ.copy()
        for key in SETTINGS_ENV_KEYS:
            environment.pop(key, None)
        environment["PYTHON_DOTENV_DISABLED"] = "1"
        environment.update(overrides)
        return subprocess.run(
            [sys.executable, "-c", SETTINGS_PROBE],
            cwd=BASE_DIR,
            env=environment,
            check=False,
            capture_output=True,
            text=True,
        )

    @staticmethod
    def secure_environment(name: str) -> dict[str, str]:
        return {
            "AUTH_RATE_LIMIT_REDIS_URL": "rediss://redis.example.test:6380/1",
            "DATABASE_URL": (
                "postgresql://user:password@db.example.test/app?sslmode=require"
            ),
            "DJANGO_ALLOWED_HOSTS": f"{name}.example.test",
            "DJANGO_CSRF_TRUSTED_ORIGINS": f"https://{name}.example.test",
            "DJANGO_ENV": name,
            "DJANGO_SECRET_KEY": "synthetic-secret-key-for-tests-only",
            "EMAIL_HOST_PASSWORD": "synthetic-email-password",
            "EMAIL_HOST_USER": "mailbox@example.test",
            "VERCEL": "1",
            "VERCEL_ENV": name,
        }

    def test_vercel_requires_explicit_django_environment(self):
        result = self.run_settings(VERCEL="1", VERCEL_ENV="preview")

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("DJANGO_ENV deve ser definida explicitamente", result.stderr)

    def test_unknown_django_environment_is_rejected(self):
        result = self.run_settings(DJANGO_ENV="staging")

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("DJANGO_ENV possui um valor inválido", result.stderr)

    def test_django_environment_must_match_vercel_environment(self):
        environment = self.secure_environment("preview")
        environment["DJANGO_ENV"] = "production"

        result = self.run_settings(**environment)

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("DJANGO_ENV deve corresponder", result.stderr)

    def test_preview_and_production_use_secure_settings(self):
        for name in ("preview", "production"):
            with self.subTest(environment=name):
                result = self.run_settings(**self.secure_environment(name))

                self.assertEqual(result.returncode, 0, result.stderr)
                settings_values = json.loads(result.stdout)
                self.assertEqual(settings_values["environment"], name)
                self.assertTrue(settings_values["is_deployment"])
                self.assertFalse(settings_values["debug"])
                self.assertFalse(settings_values["enable_realtime"])
                self.assertEqual(
                    settings_values["allowed_hosts"], [f"{name}.example.test"]
                )

    def test_preview_requires_its_own_secret_key(self):
        environment = self.secure_environment("preview")
        environment.pop("DJANGO_SECRET_KEY")

        result = self.run_settings(**environment)

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("DJANGO_SECRET_KEY não foi definida", result.stderr)

    def test_deployment_requires_shared_rate_limit_store(self):
        environment = self.secure_environment("production")
        environment.pop("AUTH_RATE_LIMIT_REDIS_URL")

        result = self.run_settings(**environment)

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("AUTH_RATE_LIMIT_REDIS_URL ou REDIS_URL", result.stderr)

    def test_production_can_share_the_existing_tls_redis(self):
        environment = self.secure_environment("production")
        environment.pop("AUTH_RATE_LIMIT_REDIS_URL")
        environment["REDIS_URL"] = "rediss://redis.example.test:6380/0"

        result = self.run_settings(**environment)

        self.assertEqual(result.returncode, 0, result.stderr)
        settings_values = json.loads(result.stdout)
        self.assertTrue(settings_values["rate_limit_uses_realtime_store"])

    def test_shared_redis_still_requires_tls(self):
        environment = self.secure_environment("production")
        environment.pop("AUTH_RATE_LIMIT_REDIS_URL")
        environment["REDIS_URL"] = "redis://redis.example.test:6379/0"

        result = self.run_settings(**environment)

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Redis do limitador deve usar rediss://", result.stderr)

    def test_preview_accepts_the_current_vercel_url(self):
        environment = self.secure_environment("preview")
        environment["VERCEL_URL"] = "pull-request-preview.vercel.app"
        environment["VERCEL_BRANCH_URL"] = "branch-preview.vercel.app"

        result = self.run_settings(**environment)

        self.assertEqual(result.returncode, 0, result.stderr)
        settings_values = json.loads(result.stdout)
        self.assertIn(
            "pull-request-preview.vercel.app", settings_values["allowed_hosts"]
        )
        self.assertIn("branch-preview.vercel.app", settings_values["allowed_hosts"])
        self.assertIn(
            "https://pull-request-preview.vercel.app",
            settings_values["csrf_trusted_origins"],
        )
        self.assertIn(
            "https://branch-preview.vercel.app",
            settings_values["csrf_trusted_origins"],
        )
        self.assertEqual(
            settings_values["rate_limit_namespace"],
            "preview:branch-preview.vercel.app",
        )

    def test_local_development_remains_available_explicitly(self):
        result = self.run_settings(DJANGO_ENV="development")

        self.assertEqual(result.returncode, 0, result.stderr)
        settings_values = json.loads(result.stdout)
        self.assertEqual(settings_values["environment"], "development")
        self.assertFalse(settings_values["is_deployment"])
        self.assertTrue(settings_values["debug"])
        self.assertTrue(settings_values["enable_realtime"])

    def test_vercel_build_runs_migrations_for_preview(self):
        vercel_config = json.loads((BASE_DIR / "vercel.json").read_text())
        build_command = vercel_config["buildCommand"]

        self.assertIn('"$VERCEL_ENV" = "preview"', build_command)
        self.assertIn("python manage.py migrate --noinput", build_command)

    def test_production_requirements_include_redis_channel_layer(self):
        for requirements_file in (
            BASE_DIR / "requirements.txt",
            BASE_DIR / "requirements" / "base.txt",
        ):
            with self.subTest(requirements_file=requirements_file):
                requirements = requirements_file.read_text().splitlines()
                self.assertIn("channels-redis==4.3.0", requirements)
