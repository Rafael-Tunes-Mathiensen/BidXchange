"""Verifique dados incompatíveis antes de iniciar as migrations da release."""

from django.core.management.base import BaseCommand, CommandError
from django.db import DEFAULT_DB_ALIAS, connections
from django.db.migrations.recorder import MigrationRecorder
from django.db.models.functions import Length

from accounts.models import Organization
from bidxchange.models import Category

PHONE_MIGRATION = ("accounts", "0010_alter_organization_phone")
CATEGORY_MIGRATION = ("bidxchange", "0004_correct_category_names")
# Nomes anteriores de 0002 e nomes aplicados por 0004; nenhuma escrita é feita aqui.
CATEGORY_NAMES = {
    "papelaria-escritorio": ("Papelaria e escritorio", "Papelaria e escritório"),
    "mobiliario": ("Mobiliario", "Mobiliário"),
    "laboratorio": ("Laboratorio", "Laboratório"),
    "alimentacao": ("Alimentacao", "Alimentação"),
    "servicos": ("Servicos", "Serviços"),
}


class Command(BaseCommand):
    help = "Verifica incompatibilidades de dados pendentes sem modificar o banco."

    def add_arguments(self, parser):
        parser.add_argument("--database", default=DEFAULT_DB_ALIAS)

    def handle(self, *args, **options):
        database = options["database"]
        connection = connections[database]
        applied = MigrationRecorder(connection).applied_migrations()
        tables = set(connection.introspection.table_names())
        blockers = []

        if PHONE_MIGRATION not in applied and Organization._meta.db_table in tables:
            count = (
                Organization.objects.using(database)
                .annotate(phone_length=Length("phone"))
                .filter(phone_length__gt=16)
                .count()
            )
            if count:
                blockers.append(f"Telefones acima de 16 caracteres: {count}.")

        if CATEGORY_MIGRATION not in applied and Category._meta.db_table in tables:
            categories = Category.objects.using(database)
            current_names = dict(
                categories.filter(slug__in=CATEGORY_NAMES).values_list("slug", "name")
            )
            collisions = 0
            customized = 0
            for slug, current_name in current_names.items():
                previous_name, target_name = CATEGORY_NAMES[slug]
                collisions += (
                    categories.filter(name=target_name).exclude(slug=slug).count()
                )
                customized += current_name not in (previous_name, target_name)
            if collisions:
                blockers.append(f"Colisões de nomes de categorias: {collisions}.")
            if customized:
                self.stdout.write(
                    self.style.WARNING(
                        f"Categorias com nomes personalizados: {customized}. "
                        "A migration pendente substituirá esses nomes; "
                        "revise o backup antes de prosseguir."
                    )
                )

        if blockers:
            raise CommandError(
                " ".join(blockers)
                + " Nenhum dado foi alterado. Faça backup e ajuste assistido "
                "antes de executar migrate."
            )
        self.stdout.write(
            self.style.SUCCESS("Dados compatíveis com as verificações da release.")
        )
