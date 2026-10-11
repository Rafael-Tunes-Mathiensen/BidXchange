import json
import os
import subprocess
import sys
import time
from contextlib import contextmanager
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import ProgrammingError, connection, transaction
from django.test import TransactionTestCase

from accounts.management.commands import migrate_release
from accounts.models import Organization
from scripts import vercel_build

# O processo filho usa exclusivamente o banco de testes criado pelo Django.
CONCURRENT_RELEASE = """
import json, os, sys
from io import StringIO
from pathlib import Path
from unittest.mock import patch
import django
django.setup()
from django.db import connections
from django.core.management import call_command
from accounts.management.commands import migrate_release
connections.close_all()
database = json.loads(os.environ['RELEASE_TEST_DATABASE'])
connections.databases['default'] = database
connections['default'].settings_dict = database
def run_command(name, **options):
    call_command(name, **options)
    if name == 'check_release_data':
        Path(os.environ['RELEASE_TEST_READY']).write_text('locked')
        sys.stdin.readline()
with patch.object(migrate_release, 'call_command', side_effect=run_command):
    call_command('migrate_release', stdout=StringIO(), verbosity=0)
"""


class ReleaseMigrationTests(TransactionTestCase):
    def run_release(self, **options):
        call_command("migrate_release", stdout=StringIO(), verbosity=0, **options)

    @contextmanager
    def concurrent_release(self):
        with TemporaryDirectory() as directory:
            ready = Path(directory) / "ready"
            environment = os.environ.copy()
            environment.update(
                PYTHON_DOTENV_DISABLED="1",
                RELEASE_TEST_DATABASE=json.dumps(connection.settings_dict),
                RELEASE_TEST_READY=str(ready),
            )
            process = subprocess.Popen(
                [sys.executable, "-c", CONCURRENT_RELEASE],
                cwd=settings.BASE_DIR,
                env=environment,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
            try:
                deadline = time.monotonic() + 20
                while not ready.exists():
                    if process.poll() is not None or time.monotonic() >= deadline:
                        self.fail("A release concorrente não adquiriu a trava a tempo.")
                    time.sleep(0.01)
                yield process
            finally:
                if process.poll() is None:
                    process.kill()
                process.communicate(timeout=10)

    def test_other_process_cannot_start_migrations_and_termination_releases_lock(self):
        with self.concurrent_release() as process:
            with (
                patch.object(migrate_release, "call_command") as runner,
                self.assertRaisesRegex(CommandError, "Outra release"),
            ):
                self.run_release(lock_timeout=0)
            runner.assert_not_called()
            process.kill()
            process.communicate(timeout=10)
        # O PostgreSQL deve liberar a trava sem intervenção administrativa.
        self.run_release(lock_timeout=0)

    def test_waiting_release_proceeds_only_after_the_other_process_finishes(self):
        with self.concurrent_release() as process:
            released = False

            def finish_other_release(seconds):
                nonlocal released
                self.assertFalse(released)
                released = True
                process.communicate(input="continue\n", timeout=15)
                self.assertEqual(process.returncode, 0)

            with patch.object(migrate_release, "time", wraps=time) as release_clock:
                release_clock.sleep.side_effect = finish_other_release
                self.run_release(lock_timeout=20)
            self.assertTrue(released)

    def test_preflight_failure_skips_migrations_and_releases_lock(self):
        with (
            patch.object(
                migrate_release, "call_command", side_effect=CommandError("bloqueio")
            ) as runner,
            self.assertRaisesRegex(CommandError, "bloqueio"),
        ):
            self.run_release()
        self.assertEqual(
            [call.args[0] for call in runner.call_args_list], ["check_release_data"]
        )
        self.run_release(lock_timeout=0)

    def test_migration_failure_releases_lock_and_is_propagated(self):
        def fail_migration(name, **options):
            if name == "migrate":
                with connection.cursor() as cursor:
                    cursor.execute("SELECT * FROM missing_release_fixture")

        with (
            patch.object(migrate_release, "call_command", side_effect=fail_migration),
            self.assertRaises(ProgrammingError),
        ):
            self.run_release()
        self.run_release(lock_timeout=0)

    def test_lock_covers_both_commands_and_survives_commits(self):
        observed = []
        with connection.Database.connect(**connection.get_connection_params()) as rival:
            rival.autocommit = True

            def inspect_lock(name, **options):
                connection.commit()
                with rival.cursor() as cursor:
                    cursor.execute(
                        "SELECT pg_try_advisory_lock(%s)",
                        [migrate_release.MIGRATION_LOCK_ID],
                    )
                    self.assertFalse(cursor.fetchone()[0])
                observed.append(name)

            with patch.object(
                migrate_release, "call_command", side_effect=inspect_lock
            ):
                self.run_release()
        self.assertEqual(observed, ["check_release_data", "migrate"])

    def test_expansion_survives_later_failure_and_old_model_can_still_write(self):
        table = connection.ops.quote_name(Organization._meta.db_table)

        def migrate_expansion(name, **options):
            if name == "migrate":
                with connection.cursor() as cursor:
                    cursor.execute(
                        f"ALTER TABLE {table} ADD COLUMN release_fixture text NULL"
                    )

        def build_step(command, **options):
            if command[2] == "migrate_release":
                self.run_release()
                raise subprocess.CalledProcessError(1, "publicação interrompida")

        try:
            with (
                patch.object(
                    migrate_release, "call_command", side_effect=migrate_expansion
                ),
                patch.object(vercel_build.subprocess, "run", side_effect=build_step),
                patch.dict(
                    os.environ,
                    {"VERCEL_ENV": "production", "DATABASE_MIGRATION_URL": "synthetic"},
                ),
                self.assertRaises(subprocess.CalledProcessError),
            ):
                vercel_build.main()
            # A versão anterior do modelo continua lendo e gravando após a falha.
            organization = Organization.objects.create(
                kind="INSTITUTION",
                legal_name="Instituição fictícia",
                email="release-fixture@example.test",
                cnpj="12345678000191",
                phone="+5511999999999",
            )
            organization.refresh_from_db()
            self.assertEqual(organization.legal_name, "Instituição fictícia")
            with connection.cursor() as cursor:
                cursor.execute(
                    f"SELECT release_fixture FROM {table} WHERE id = %s",
                    [organization.pk],
                )
                self.assertIsNone(cursor.fetchone()[0])
        finally:
            with connection.cursor() as cursor:
                cursor.execute(
                    f"ALTER TABLE {table} DROP COLUMN IF EXISTS release_fixture"
                )

    def test_invalid_timeout_is_rejected_before_any_command(self):
        for timeout in (-1, float("nan"), float("inf")):
            with (
                self.subTest(timeout=timeout),
                self.assertRaisesRegex(CommandError, "finito"),
            ):
                self.run_release(lock_timeout=timeout)

    def test_command_rejects_transaction_wrapping_migrations(self):
        with transaction.atomic(), self.assertRaisesRegex(CommandError, "transação"):
            self.run_release()
