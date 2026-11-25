"""Regression tests for the repository-owned harness and its instructions."""

from __future__ import annotations

import importlib.util
import re
import subprocess
import sys
import tempfile
import unittest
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
    def test_quick_contains_harness_and_quality_checks(self) -> None:
        with patch.object(HARNESS, "executable", side_effect=lambda name: name):
            commands = [" ".join(step.command) for step in HARNESS.plan("quick")]
        for expected in (
            "manage.py check",
            "makemigrations --check --dry-run",
            "ruff check .",
            "run check:ui",
            "unittest discover",
        ):
            self.assertTrue(any(expected in command for command in commands), expected)

    def test_failed_command_stops_following_checks(self) -> None:
        steps = [HARNESS.Step("one", ("one",)), HARNESS.Step("two", ("two",))]
        with patch.object(
            HARNESS.subprocess,
            "run",
            side_effect=subprocess.CalledProcessError(2, ("one",)),
        ) as command:
            with self.assertRaises(subprocess.CalledProcessError):
                HARNESS.run(steps)
        command.assert_called_once()

    def test_deployment_or_remote_database_stops_before_running_checks(self) -> None:
        for config in (
            {"DJANGO_ENV": "production"},
            {"DJANGO_ENV": "preview"},
            {"VERCEL_ENV": "preview"},
            {"VERCEL": "1"},
            {"DATABASE_URL": "postgresql://user:synthetic@remote.example.test/app"},
            {"DATABASE_URL": "postgresql://[invalid"},
        ):
            with (
                self.subTest(config=config),
                patch.object(
                    HARNESS,
                    "configuration_value",
                    side_effect=lambda key, values=config: values.get(key, ""),
                ),
                patch.object(HARNESS, "run") as runner,
                patch.object(HARNESS, "plan") as planner,
                patch("sys.stderr"),
            ):
                self.assertEqual(HARNESS.main(["full"]), 1)
                planner.assert_not_called()
                runner.assert_not_called()

    def test_local_database_addresses_are_allowed(self) -> None:
        for database in (
            "",
            "postgresql://localhost/app",
            "postgresql://127.0.0.1/app",
            "postgresql://[::1]/app",
        ):
            with (
                self.subTest(database=database),
                patch.object(
                    HARNESS,
                    "configuration_value",
                    side_effect=lambda key, value=database: (
                        value if key == "DATABASE_URL" else ""
                    ),
                ),
            ):
                HARNESS.ensure_local_environment()

    def test_redaction_covers_environment_and_dotenv_without_hiding_public_text(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / ".env").write_text(
                'DATABASE_URL="postgresql://synthetic-db/app"\n'
                "export EMAIL_HOST_PASSWORD=synthetic-mail-secret\n",
                encoding="utf-8-sig",
            )
            with (
                patch.object(HARNESS, "ROOT", root),
                patch.dict(
                    HARNESS.os.environ, {"API_KEY": "synthetic-api-key"}, clear=True
                ),
            ):
                result = HARNESS.redact_secrets(
                    "OK synthetic-api-key postgresql://synthetic-db/app "
                    "synthetic-mail-secret"
                )
            self.assertEqual(result, "OK [REDACTED] [REDACTED] [REDACTED]")

    def test_environment_overrides_dotenv_configuration(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / ".env").write_text(
                'export DJANGO_ENV="production"\n', encoding="utf-8-sig"
            )
            with (
                patch.object(HARNESS, "ROOT", root),
                patch.dict(HARNESS.os.environ, {}, clear=True),
            ):
                self.assertEqual(
                    HARNESS.configuration_value("DJANGO_ENV"), "production"
                )
                with patch.dict(HARNESS.os.environ, {"DJANGO_ENV": "development"}):
                    self.assertEqual(
                        HARNESS.configuration_value("DJANGO_ENV"), "development"
                    )

    def test_full_and_specific_profiles_include_their_executable_suites(self) -> None:
        with patch.object(HARNESS, "executable", side_effect=lambda name: name):
            plans = {
                profile: [step.command for step in HARNESS.plan(profile)]
                for profile in ("quick", "backend", "frontend", "full")
            }
        django = (sys.executable, "manage.py", "test")
        javascript = ("npm", "run", "test:ui")
        self.assertIn(django, plans["backend"])
        self.assertNotIn(javascript, plans["backend"])
        self.assertIn(javascript, plans["frontend"])
        self.assertNotIn(django, plans["frontend"])
        self.assertIn(django, plans["full"])
        self.assertIn(javascript, plans["full"])
        self.assertNotIn(django, plans["quick"])
        self.assertNotIn(javascript, plans["quick"])

    def test_diff_base_rejects_shell_input(self) -> None:
        with patch.dict(HARNESS.os.environ, {"HARNESS_DIFF_BASE": "HEAD; rm -rf /"}):
            with self.assertRaisesRegex(RuntimeError, "SHA Git"):
                HARNESS.diff_step()

    def test_context_links_and_backticked_paths_exist(self) -> None:
        sources = [ROOT / "AGENTS.md", *sorted((ROOT / ".agents").rglob("*.md"))]
        prefixes = (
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
                self.assertTrue(
                    (source.parent / target.split("#", 1)[0]).exists(),
                    f"{source}: {target}",
                )
            if source.parent.name == "context":
                for target in re.findall(r"`([^`]+)`", body):
                    if target.startswith(prefixes) and " " not in target:
                        self.assertTrue((ROOT / target).exists(), f"{source}: {target}")

    def test_pr_evidence_is_visual_only_and_validation_is_separate(self) -> None:
        template = (ROOT / ".github/pull_request_template.md").read_text(
            encoding="utf-8"
        )
        headings = list(re.finditer(r"^## .+$", template, re.MULTILINE))
        evidence_heading = next(
            heading for heading in headings if "Evid" in heading.group()
        )
        next_heading = next(
            heading
            for heading in headings
            if heading.start() > evidence_heading.start()
        )
        section = template[evidence_heading.end() : next_heading.start()]
        self.assertNotRegex(
            section, r"(?:adicione|inclua|cite).*(?:logs?|testes?|comandos?|links?)"
        )
        self.assertIn("screenshots", section.lower())


if __name__ == "__main__":
    unittest.main()
