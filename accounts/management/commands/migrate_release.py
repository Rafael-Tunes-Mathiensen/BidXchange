"""Serialize a checagem e as migrations na mesma sessão PostgreSQL direta."""

import math
import time

from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import DEFAULT_DB_ALIAS, connections

# Constante compartilhada por todas as versões; a trava é específica do banco.
MIGRATION_LOCK_ID = 0x426964586368


class Command(BaseCommand):
    help = "Aplica migrations com exclusão mútua; exige PostgreSQL direto, sem pooler."

    def add_arguments(self, parser):
        parser.add_argument("--database", default=DEFAULT_DB_ALIAS)
        parser.add_argument("--lock-timeout", type=float, default=60)

    def handle(self, *args, **options):
        timeout = options["lock_timeout"]
        if not math.isfinite(timeout) or timeout < 0:
            raise CommandError("--lock-timeout deve ser finito e não negativo.")
        database = options["database"]
        connection = connections[database]
        if connection.vendor != "postgresql":
            raise CommandError("migrate_release exige PostgreSQL.")
        if connection.in_atomic_block or not connection.get_autocommit():
            raise CommandError("migrate_release não pode executar dentro de transação.")

        deadline = time.monotonic() + timeout
        try:
            with connection.cursor() as cursor:
                while True:
                    cursor.execute(
                        "SELECT pg_try_advisory_lock(%s)", [MIGRATION_LOCK_ID]
                    )
                    if cursor.fetchone()[0]:
                        break
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        raise CommandError(
                            "Outra release mantém a trava de migrations. "
                            "Prazo de espera esgotado; nenhuma migration foi iniciada."
                        )
                    time.sleep(min(0.25, remaining))

                self.stdout.write("Trava de migrations adquirida.")
                command_options = {
                    "database": database,
                    "stdout": self.stdout,
                    "stderr": self.stderr,
                    "verbosity": options["verbosity"],
                }
                call_command("check_release_data", **command_options)
                call_command("migrate", interactive=False, **command_options)
        finally:
            # Fechar a própria sessão libera a trava mesmo após erro de DDL.
            # Não use outra conexão nem uma única transação envolvendo migrations.
            connection.close()
