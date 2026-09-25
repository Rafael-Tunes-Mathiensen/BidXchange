"""Regression tests for the repository-owned harness and its instructions."""

from __future__ import annotations

import importlib.util
import re
import subprocess
import sys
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
