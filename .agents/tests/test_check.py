"""Regression tests for the repository-owned harness."""

from __future__ import annotations

import importlib.util
import io
import re
import subprocess
import sys
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    "bidxchange_harness", ROOT / ".agents/check.py"
)
assert SPEC and SPEC.loader
HARNESS = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = HARNESS
SPEC.loader.exec_module(HARNESS)


class HarnessTests(unittest.TestCase):
    def test_full_covers_both_suites_and_quality_gates(self) -> None:
        with patch.object(HARNESS, "executable", side_effect=lambda name: name):
            commands = [step.command for step in HARNESS.plan("full")]
        rendered = [" ".join(command) for command in commands]
        for required in (
            "manage.py check",
            "makemigrations --check --dry-run",
            "collectstatic --dry-run --noinput",
            "ruff check .",
            "ruff format --check .",
            "run check:ui",
            "run lint:styles",
            "run test:ui",
            "manage.py test",
            "unittest discover",
        ):
            with self.subTest(required=required):
                self.assertTrue(any(required in command for command in rendered))

    def test_failed_command_stops_following_checks(self) -> None:
        steps = [HARNESS.Step("primeiro", ("one",)), HARNESS.Step("segundo", ("two",))]
        with patch.object(HARNESS.subprocess, "run") as command:
            command.side_effect = subprocess.CalledProcessError(2, ("one",))
            with self.assertRaises(subprocess.CalledProcessError):
                HARNESS.run(steps)
        command.assert_called_once()

    def test_failure_reports_command_output_and_exit_code(self) -> None:
        error = subprocess.CalledProcessError(
            7, ("node", "--check"), output="erro real"
        )
        report = io.StringIO()
        with (
            patch.object(HARNESS, "validate_root"),
            patch.object(HARNESS, "ensure_local_environment"),
            patch.object(HARNESS, "plan", return_value=[]),
            patch.object(HARNESS, "run", side_effect=error),
            redirect_stderr(report),
        ):
            self.assertEqual(HARNESS.main(["frontend"]), 7)
        self.assertIn("erro real", report.getvalue())
        self.assertIn("node --check", report.getvalue())

    def test_diff_base_rejects_non_sha_input(self) -> None:
        with patch.dict(HARNESS.os.environ, {"HARNESS_DIFF_BASE": "HEAD; rm -rf /"}):
            with self.assertRaisesRegex(RuntimeError, "SHA Git"):
                HARNESS.diff_step()

    def test_rejects_deployment_and_remote_database_without_exposing_url(self) -> None:
        with patch.dict(HARNESS.os.environ, {"DJANGO_ENV": "production"}):
            with self.assertRaisesRegex(RuntimeError, "ambiente de deploy"):
                HARNESS.ensure_local_environment()
        remote = "postgresql://private:secret@database.example/bidxchange"
        with patch.dict(
            HARNESS.os.environ,
            {"DJANGO_ENV": "development", "DATABASE_URL": remote},
        ):
            with self.assertRaises(RuntimeError) as error:
                HARNESS.ensure_local_environment()
        self.assertNotIn(remote, str(error.exception))

    def test_redacts_secret_values_from_failed_command_output(self) -> None:
        with patch.dict(
            HARNESS.os.environ, {"DJANGO_SECRET_KEY": "example-private-key"}
        ):
            output = HARNESS.redact_secrets("failed: example-private-key")
        self.assertEqual(output, "failed: [REDACTED]")

    def test_context_references_exist(self) -> None:
        sources = [ROOT / "AGENTS.md", *sorted((ROOT / ".agents").rglob("*.md"))]
        project_prefixes = (
            "accounts/",
            "bidxchange/",
            "config/",
            "frontend/",
            "static/",
            "templates/",
            ".github/",
            ".agents/",
        )
        for source in sources:
            body = source.read_text(encoding="utf-8")
            for target in re.findall(r"\[[^\]]+\]\(([^)]+)\)", body):
                if target.startswith(("https://", "http://", "#")):
                    continue
                with self.subTest(source=source.name, target=target):
                    self.assertTrue((source.parent / target.split("#", 1)[0]).exists())
            if source.parent.name != "context":
                continue
            for target in re.findall(r"`([^`]+)`", body):
                if not target.startswith(project_prefixes) or " " in target:
                    continue
                with self.subTest(source=source.name, target=target):
                    self.assertTrue((ROOT / target).exists())


if __name__ == "__main__":
    unittest.main()
