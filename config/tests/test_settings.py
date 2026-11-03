from __future__ import annotations

import json
import os
import subprocess
import sys
import tomllib
from pathlib import Path
from unittest.mock import patch

from django.test import SimpleTestCase

from scripts import vercel_build

BASE_DIR = Path(__file__).resolve().parents[2]
SETTINGS_ENV_KEYS = {
    "DATABASE_URL",
    "DATABASE_MIGRATION_URL",
    "DJANGO_ALLOWED_HOSTS",
    "DJANGO_CSRF_TRUSTED_ORIGINS",
    "DJANGO_ENV",
    "DJANGO_SECRET_KEY",
    "EMAIL_HOST_PASSWORD",
    "EMAIL_HOST_USER",
    "ENABLE_REALTIME",
    "PYTHON_DOTENV_DISABLED",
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
    "conn_max_age": settings.DATABASES["default"]["CONN_MAX_AGE"],
    "disable_server_side_cursors": settings.DATABASES["default"].get(
        "DISABLE_SERVER_SIDE_CURSORS", False
    ),
    "enable_realtime": settings.ENABLE_REALTIME,
    "environment": settings.ENVIRONMENT,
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
                self.assertEqual(settings_values["conn_max_age"], 0)
                self.assertTrue(settings_values["disable_server_side_cursors"])
                self.assertEqual(
                    settings_values["allowed_hosts"], [f"{name}.example.test"]
                )

    def test_preview_requires_its_own_secret_key(self):
        environment = self.secure_environment("preview")
        environment.pop("DJANGO_SECRET_KEY")

        result = self.run_settings(**environment)

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("DJANGO_SECRET_KEY não foi definida", result.stderr)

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

    def test_local_development_remains_available_explicitly(self):
        result = self.run_settings(DJANGO_ENV="development")

        self.assertEqual(result.returncode, 0, result.stderr)
        settings_values = json.loads(result.stdout)
        self.assertEqual(settings_values["environment"], "development")
        self.assertFalse(settings_values["is_deployment"])
        self.assertTrue(settings_values["debug"])
        self.assertTrue(settings_values["enable_realtime"])
        self.assertEqual(settings_values["conn_max_age"], 0)
        self.assertFalse(settings_values["disable_server_side_cursors"])

    def test_vercel_entrypoint_is_explicitly_asgi(self):
        project_config = tomllib.loads((BASE_DIR / "pyproject.toml").read_text())

        self.assertEqual(
            project_config["tool"]["vercel"]["entrypoint"],
            "config.asgi:application",
        )
        requirements = {
            line
            for line in (BASE_DIR / "requirements.txt").read_text().splitlines()
            if line and not line.startswith("#")
        }
        self.assertEqual(set(project_config["project"]["dependencies"]), requirements)

    def test_vercel_build_command_respects_schema_limit(self):
        vercel_config = json.loads((BASE_DIR / "vercel.json").read_text())
        build_command = vercel_config["buildCommand"]

        self.assertEqual(build_command, "python scripts/vercel_build.py")
        self.assertLessEqual(len(build_command), 256)

    def test_vercel_build_uses_direct_connection_for_production(self):
        environment = {
            "VERCEL_ENV": "production",
            "DATABASE_URL": "postgresql://pooled.example.test/app",
            "DATABASE_MIGRATION_URL": "postgresql://direct.example.test/app",
        }
        with patch.dict(os.environ, environment, clear=True):
            with patch.object(vercel_build.subprocess, "run") as runner:
                vercel_build.main()

        self.assertEqual(
            [invocation.args[0][2] for invocation in runner.call_args_list],
            ["collectstatic", "migrate_release"],
        )
        self.assertEqual(
            runner.call_args_list[0].kwargs["env"]["DATABASE_URL"],
            environment["DATABASE_URL"],
        )
        self.assertEqual(
            runner.call_args_list[1].kwargs["env"]["DATABASE_URL"],
            environment["DATABASE_MIGRATION_URL"],
        )
        for invocation in runner.call_args_list:
            self.assertTrue(invocation.kwargs["check"])

    def test_deploy_without_direct_connection_stops_before_build_or_migrations(self):
        for target in ("preview", "production"):
            with (
                self.subTest(environment=target),
                patch.dict(os.environ, {"VERCEL_ENV": target}, clear=True),
                patch.object(vercel_build.subprocess, "run") as runner,
                self.assertRaisesRegex(SystemExit, "DATABASE_MIGRATION_URL"),
            ):
                vercel_build.main()
            runner.assert_not_called()

    def test_static_failure_does_not_start_migrations(self):
        for target in ("preview", "production"):
            with (
                self.subTest(environment=target),
                patch.dict(
                    os.environ,
                    {"VERCEL_ENV": target, "DATABASE_MIGRATION_URL": "synthetic"},
                    clear=True,
                ),
                patch.object(
                    vercel_build.subprocess,
                    "run",
                    side_effect=subprocess.CalledProcessError(1, "collectstatic"),
                ) as runner,
                self.assertRaises(subprocess.CalledProcessError),
            ):
                vercel_build.main()
            runner.assert_called_once()
            self.assertEqual(runner.call_args.args[0][2], "collectstatic")

    def test_preview_also_uses_serialized_migrations(self):
        with (
            patch.dict(
                os.environ,
                {"VERCEL_ENV": "preview", "DATABASE_MIGRATION_URL": "synthetic"},
                clear=True,
            ),
            patch.object(vercel_build.subprocess, "run") as runner,
        ):
            vercel_build.main()
        self.assertEqual(runner.call_args.args[0][2], "migrate_release")

    def test_local_build_only_collects_static_files(self):
        with (
            patch.dict(os.environ, {}, clear=True),
            patch.object(vercel_build.subprocess, "run") as runner,
        ):
            vercel_build.main()
        runner.assert_called_once()
        self.assertEqual(runner.call_args.args[0][2], "collectstatic")

    def test_migration_failure_fails_the_build(self):
        with (
            patch.dict(
                os.environ,
                {"VERCEL_ENV": "production", "DATABASE_MIGRATION_URL": "synthetic"},
                clear=True,
            ),
            patch.object(
                vercel_build.subprocess,
                "run",
                side_effect=[None, subprocess.CalledProcessError(1, "migrate_release")],
            ),
            self.assertRaises(subprocess.CalledProcessError),
        ):
            vercel_build.main()

    def test_production_requirements_include_redis_channel_layer(self):
        for requirements_file in (
            BASE_DIR / "requirements.txt",
            BASE_DIR / "requirements" / "base.txt",
        ):
            with self.subTest(requirements_file=requirements_file):
                requirements = requirements_file.read_text().splitlines()
                self.assertIn("channels-redis==4.3.0", requirements)
