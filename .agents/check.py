#!/usr/bin/env python
"""Run the BidXchange development checks from a repository checkout."""

from __future__ import annotations

import argparse
import importlib.util
import os
import re
import shlex
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
STATIC_JS_DIRS = (
    Path("static/ui/js"),
    Path("accounts/static/accounts/js"),
    Path("bidxchange/static/bidxchange/js"),
)
SUPPORTED_PYTHON = {(3, 12), (3, 13), (3, 14)}


@dataclass(frozen=True)
class Step:
    name: str
    command: tuple[str, ...]


def executable(name: str) -> str:
    found = shutil.which(name)
    if found is None:
        raise RuntimeError(f"Ferramenta ausente: {name}. Consulte .agents/README.md.")
    return found


def validate_root() -> None:
    if not all(
        (ROOT / path).exists() for path in ("manage.py", "package.json", "AGENTS.md")
    ):
        raise RuntimeError("Estrutura do BidXchange incompleta.")
    if Path.cwd().resolve() != ROOT:
        raise RuntimeError("Execute o harness na raiz do repositório BidXchange.")


def configuration_value(name: str) -> str:
    if name in os.environ:
        return os.environ[name].strip()
    dotenv = ROOT / ".env"
    if not dotenv.exists():
        return ""
    for line in dotenv.read_text(encoding="utf-8-sig").splitlines():
        key, separator, value = line.strip().removeprefix("export ").partition("=")
        if separator and key.strip() == name:
            return value.strip().strip("\"'")
    return ""


def redact_secrets(output: str) -> str:
    sensitive = re.compile(
        r"SECRET|PASSWORD|TOKEN|API.?KEY|DATABASE_URL|REDIS_URL", re.I
    )
    values = {
        value for name, value in os.environ.items() if sensitive.search(name) and value
    }
    dotenv = ROOT / ".env"
    if dotenv.exists():
        for line in dotenv.read_text(encoding="utf-8-sig").splitlines():
            name, separator, value = line.strip().removeprefix("export ").partition("=")
            if separator and sensitive.search(name):
                value = value.strip().strip("\"'")
                if value:
                    values.add(value)
    for value in sorted(values, key=len, reverse=True):
        output = output.replace(value, "[REDACTED]")
    return output


def ensure_local_environment() -> None:
    django_environment = configuration_value("DJANGO_ENV").lower()
    if (
        django_environment not in {"", "development"}
        or configuration_value("VERCEL_ENV")
        or configuration_value("VERCEL") == "1"
    ):
        raise RuntimeError(
            "Não execute checks de desenvolvimento com ambiente de deploy ativo."
        )
    database_url = configuration_value("DATABASE_URL")
    try:
        database_host = urlparse(database_url).hostname if database_url else None
    except ValueError:
        database_host = None
    if database_url and database_host not in {
        "localhost",
        "127.0.0.1",
        "::1",
    }:
        raise RuntimeError("Os checks de desenvolvimento exigem banco local.")


def diff_step() -> Step:
    base = os.getenv("HARNESS_DIFF_BASE", "").strip()
    if base:
        if not re.fullmatch(r"[0-9a-fA-F]{40}", base):
            raise RuntimeError(
                "HARNESS_DIFF_BASE deve ser um SHA Git de 40 caracteres."
            )
        if base != "0" * 40:
            return Step(
                "Integridade do diff",
                (executable("git"), "diff", "--check", base, "HEAD"),
            )
    return Step("Integridade do diff local", (executable("git"), "diff", "--check"))


def backend_quality(*, collectstatic: bool) -> list[Step]:
    python = sys.executable
    steps = [
        Step("Django system check", (python, "manage.py", "check")),
        Step(
            "Migrations pendentes",
            (python, "manage.py", "makemigrations", "--check", "--dry-run"),
        ),
    ]
    if collectstatic:
        steps.append(
            Step(
                "Collectstatic em dry-run",
                (
                    python,
                    "manage.py",
                    "collectstatic",
                    "--dry-run",
                    "--noinput",
                    "--verbosity",
                    "0",
                ),
            )
        )
    steps.extend(
        (
            Step("Ruff lint", (python, "-m", "ruff", "check", ".")),
            Step("Ruff format", (python, "-m", "ruff", "format", "--check", ".")),
        )
    )
    return steps


def frontend_quality() -> list[Step]:
    npm = executable("npm")
    node = executable("node")
    steps = [
        Step("Distribuição Bootstrap", (npm, "run", "check:ui")),
        Step("Stylelint", (npm, "run", "lint:styles")),
    ]
    scripts = sorted(
        path for directory in STATIC_JS_DIRS for path in (ROOT / directory).glob("*.js")
    )
    if not scripts:
        raise RuntimeError(
            "Nenhum JavaScript de aplicação foi encontrado para validação."
        )
    steps.extend(
        Step("Sintaxe JavaScript", (node, "--check", str(path.relative_to(ROOT))))
        for path in scripts
    )
    return steps


def plan(profile: str) -> list[Step]:
    if profile == "frontend":
        return frontend_quality() + [
            Step("Testes JavaScript", (executable("npm"), "run", "test:ui"))
        ]

    steps = [diff_step()]
    steps.extend(backend_quality(collectstatic=profile in {"backend", "full"}))
    steps.append(
        Step(
            "Testes do harness",
            (sys.executable, "-m", "unittest", "discover", "-s", ".agents/tests"),
        )
    )
    if profile in {"quick", "full"}:
        steps.extend(frontend_quality())
    if profile in {"backend", "full"}:
        steps.append(Step("Testes Django", (sys.executable, "manage.py", "test")))
    if profile == "full":
        steps.append(Step("Testes JavaScript", (executable("npm"), "run", "test:ui")))
    return steps


def doctor() -> bool:
    node = shutil.which("node")
    node_24 = False
    if node:
        try:
            version = subprocess.run(
                (node, "--version"),
                cwd=ROOT,
                check=True,
                capture_output=True,
                text=True,
                errors="replace",
            ).stdout.strip()
            node_24 = version.startswith("v24.")
        except (OSError, subprocess.CalledProcessError):
            pass
    checks = {
        "Python 3.12–3.14": sys.version_info[:2] in SUPPORTED_PYTHON,
        "Git": shutil.which("git") is not None,
        "Node.js 24": node_24,
        "npm": shutil.which("npm") is not None,
        "Ruff no Python ativo": importlib.util.find_spec("ruff") is not None,
        "Dependências npm instaladas": (ROOT / "node_modules").is_dir(),
    }
    for label, passed in checks.items():
        print(f"{'OK' if passed else 'FALTA'}: {label}")
    print("O backend verifica a conexão com o banco ao executar a suíte Django.")
    return all(checks.values())


def run(steps: list[Step]) -> None:
    for step in steps:
        print(f"\n[{step.name}] > {shlex.join(step.command)}", flush=True)
        subprocess.run(
            step.command,
            cwd=ROOT,
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            errors="replace",
        )
        print(f"OK: {step.name}", flush=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "profile", choices=("doctor", "quick", "frontend", "backend", "full")
    )
    args = parser.parse_args(argv)
    try:
        validate_root()
        if args.profile == "doctor":
            return 0 if doctor() else 1
        ensure_local_environment()
        run(plan(args.profile))
    except subprocess.CalledProcessError as exc:
        if exc.stdout:
            print(redact_secrets(exc.stdout), file=sys.stderr)
        print(
            f"\nFalhou com código {exc.returncode}: {shlex.join(exc.cmd)}",
            file=sys.stderr,
        )
        return exc.returncode or 1
    except (OSError, RuntimeError) as exc:
        print(f"\nHarness interrompido: {exc}", file=sys.stderr)
        return 1
    print(f"\nPerfil {args.profile} concluído.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
