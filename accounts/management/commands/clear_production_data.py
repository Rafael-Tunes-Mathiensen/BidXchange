"""Preview or remove operational application data from a production database."""

from django.apps import apps
from django.conf import settings
from django.contrib.admin.models import LogEntry
from django.contrib.sessions.models import Session
from django.core.management.base import BaseCommand, CommandError
from django.db import DEFAULT_DB_ALIAS, connections, transaction
from django.db.models.deletion import Collector

from accounts.management.commands.migrate_release import MIGRATION_LOCK_ID


class Command(BaseCommand):
    help = (
        "Exibe contagens dos dados operacionais; com --execute e confirmação "
        "do banco, remove os registros em transação."
    )

    def add_arguments(self, parser):
        default_database = (
            "migration" if settings.ENVIRONMENT == "production" else DEFAULT_DB_ALIAS
        )
        parser.add_argument("--database", default=default_database)
        parser.add_argument("--execute", action="store_true")
        parser.add_argument(
            "--writes-paused",
            action="store_true",
            help="Confirma que os processos que gravam dados estão pausados.",
        )
        parser.add_argument(
            "--confirm-target",
            help="Alvo banco@host:porta exibido na prévia; obrigatório com --execute.",
        )

    def handle(self, *args, **options):
        database = options["database"]
        if settings.ENVIRONMENT != "production":
            raise CommandError(
                "A limpeza só pode ser executada com DJANGO_ENV=production."
            )
        if database != "migration" or database not in connections.databases:
            raise CommandError(
                "A limpeza exige a conexão direta migration, configurada por "
                "DATABASE_MIGRATION_URL."
            )
        connection = connections[database]
        if connection.vendor != "postgresql":
            raise CommandError("A limpeza exige PostgreSQL.")
        if connection.in_atomic_block or not connection.get_autocommit():
            raise CommandError("A limpeza não pode iniciar dentro de uma transação.")

        database_settings = connection.settings_dict
        host = database_settings["HOST"]
        port = database_settings["PORT"]
        if not host or not port:
            raise CommandError(
                "DATABASE_MIGRATION_URL deve identificar explicitamente host e porta."
            )
        if ":" in host and not host.startswith("["):
            host = f"[{host}]"
        target = "{}@{}:{}".format(
            database_settings["NAME"],
            host,
            port,
        )
        if options["execute"] and options["confirm_target"] != target:
            raise CommandError(
                "Confirmação ausente ou diferente do alvo direto exibido. "
                "Nenhum registro foi alterado."
            )
        if not options["execute"] and options["confirm_target"]:
            raise CommandError("Use --confirm-target somente junto com --execute.")
        if options["execute"] and not options["writes_paused"]:
            raise CommandError(
                "Pause os processos que gravam dados e confirme com --writes-paused."
            )

        models = self.get_operational_models()
        counts = [
            (model, model._default_manager.using(database).count()) for model in models
        ]
        self.stdout.write(f"Alvo direto: {target} (PostgreSQL)")
        self.stdout.write("Registros por modelo:")
        for model, count in counts:
            self.stdout.write(f"  {model._meta.label}: {count}")
        if not options["execute"]:
            self.stdout.write("Prévia somente leitura; nenhum dado foi alterado.")
            return

        self.delete_data(connection, database, models)
        self.stdout.write(self.style.SUCCESS("Dados operacionais removidos."))

    @staticmethod
    def get_operational_models():
        models = [
            model
            for label in ("accounts", "bidxchange")
            for model in apps.get_app_config(label).get_models()
            if model._meta.label != "bidxchange.Category"
        ]
        models.extend((Session, LogEntry))
        return tuple(dict.fromkeys(models))

    @staticmethod
    def delete_data(connection, database, models):
        # Keep migrations serialized with release operations. The lock is
        # session-scoped and the connection close releases it on every path.
        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_try_advisory_lock(%s)", [MIGRATION_LOCK_ID])
            if not cursor.fetchone()[0]:
                raise CommandError(
                    "Outra operação de release mantém a trava; nenhum dado foi "
                    "removido."
                )
        try:
            with transaction.atomic(using=database):
                collector = Collector(using=database)
                # Seed every selected model first without traversing relations.
                # This lets PROTECT relations recognize that their referenced
                # rows are part of the same wipe when the full graph is collected.
                for model in models:
                    collector.collect(
                        model._default_manager.using(database).all(),
                        collect_related=False,
                    )
                for model in models:
                    collector.collect(model._default_manager.using(database).all())
                collector.delete()
        finally:
            connection.close()
