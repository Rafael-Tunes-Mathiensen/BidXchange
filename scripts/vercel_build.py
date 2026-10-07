"""Executa o build da Vercel sem incluir URLs de banco no comando registrado."""

from __future__ import annotations

import os
import subprocess
import sys


def main() -> None:
    environment = os.environ.copy()
    migration_url = environment.get("DATABASE_MIGRATION_URL")
    if migration_url:
        environment["DATABASE_URL"] = migration_url

    vercel_environment = environment.get("VERCEL_ENV")
    if vercel_environment == "production":
        subprocess.run(
            [sys.executable, "manage.py", "check_release_data"],
            check=True,
            env=environment,
        )
    if vercel_environment in {"production", "preview"}:
        subprocess.run(
            [sys.executable, "manage.py", "migrate", "--noinput"],
            check=True,
            env=environment,
        )
    subprocess.run(
        [sys.executable, "manage.py", "collectstatic", "--noinput"],
        check=True,
        env=environment,
    )


if __name__ == "__main__":
    main()
