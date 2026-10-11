"""Executa o build da Vercel sem incluir URLs de banco no comando registrado."""

from __future__ import annotations

import os
import subprocess
import sys


def main() -> None:
    environment = os.environ.copy()
    vercel_environment = environment.get("VERCEL_ENV")
    is_deployment = vercel_environment in {"production", "preview"}
    migration_url = environment.get("DATABASE_MIGRATION_URL")
    if is_deployment and not migration_url:
        raise SystemExit(
            "DATABASE_MIGRATION_URL deve apontar para uma conexão direta "
            "ao banco deste ambiente antes de executar migrations."
        )

    # Uma falha na preparação dos estáticos não deve alterar o banco.
    subprocess.run(
        [sys.executable, "manage.py", "collectstatic", "--noinput"],
        check=True,
        env=environment,
    )
    if is_deployment:
        migration_environment = environment.copy()
        migration_environment["DATABASE_URL"] = migration_url
        subprocess.run(
            [sys.executable, "manage.py", "migrate_release"],
            check=True,
            env=migration_environment,
        )


if __name__ == "__main__":
    main()
