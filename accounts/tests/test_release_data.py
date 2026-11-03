from io import StringIO
from unittest.mock import patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase
from django.test.utils import CaptureQueriesContext

from bidxchange.models import Category


class ReleaseDataCheckTests(TransactionTestCase):
    def setUp(self):
        executor = MigrationExecutor(connection)
        self.latest = executor.loader.graph.leaf_nodes()
        targets = [
            ("accounts", "0009_alter_organization_kind_and_more"),
            ("bidxchange", "0003_alter_proposal_status"),
        ]
        executor.migrate(targets)
        apps = executor.loader.project_state(targets).apps
        self.organization_model = apps.get_model("accounts", "Organization")
        # O esquema migrado é anterior ao model atual: use o model histórico.
        self.category_model = apps.get_model("bidxchange", "Category")

    def tearDown(self):
        # Remova somente fixtures incompatíveis antes de restaurar o esquema.
        self.organization_model.objects.filter(email="fixture@example.com").delete()
        self.category_model.objects.filter(slug="release-conflict").delete()
        MigrationExecutor(connection).migrate(self.latest)
        super().tearDown()

    def create_organization(self, phone):
        return self.organization_model.objects.create(
            kind="INSTITUTION",
            legal_name="Instituição de teste",
            email="fixture@example.com",
            cnpj="12345678000191",
            phone=phone,
        )

    def create_category_collision(self):
        self.category_model.objects.update_or_create(
            slug="mobiliario", defaults={"name": "Mobiliario"}
        )
        self.category_model.objects.create(slug="release-conflict", name="Mobiliário")

    def assert_no_writes(self, captured):
        for query in captured.captured_queries:
            self.assertNotRegex(
                query["sql"], r"(?i)^\s*(INSERT|UPDATE|DELETE|CREATE|ALTER|DROP)\b"
            )

    def test_pending_migrations_report_all_blockers_without_writing_or_pii(self):
        phone = "+55119999999999999"
        organization = self.create_organization(phone)
        self.create_category_collision()

        with CaptureQueriesContext(connection) as captured:
            with self.assertRaises(CommandError) as raised:
                call_command("check_release_data", stdout=StringIO())

        message = str(raised.exception)
        self.assertIn("Telefones acima de 16 caracteres: 1", message)
        self.assertIn("Colisões de nomes de categorias: 1", message)
        for value in (
            phone,
            organization.legal_name,
            "Mobiliário",
            "fixture@example.com",
        ):
            self.assertNotIn(value, message)
        self.assert_no_writes(captured)
        organization.refresh_from_db()
        self.assertEqual(organization.phone, phone)
        self.assertEqual(
            self.category_model.objects.get(slug="mobiliario").name, "Mobiliario"
        )

    def test_compatible_data_warns_about_custom_names_without_changing_them(self):
        organization = self.create_organization("+123456789012345")
        self.category_model.objects.update_or_create(
            slug="mobiliario", defaults={"name": "Categoria personalizada"}
        )
        output = StringIO()
        with CaptureQueriesContext(connection) as captured:
            call_command("check_release_data", stdout=output)

        self.assertIn("Categorias com nomes personalizados: 1", output.getvalue())
        self.assertNotIn("Categoria personalizada", output.getvalue())
        self.assertIn("Dados compatíveis", output.getvalue())
        self.assert_no_writes(captured)
        organization.refresh_from_db()
        self.assertEqual(organization.phone, "+123456789012345")
        self.assertEqual(
            self.category_model.objects.get(slug="mobiliario").name,
            "Categoria personalizada",
        )

    def test_already_applied_migrations_do_not_recheck_domain_data(self):
        MigrationExecutor(connection).migrate(self.latest)
        self.category_model = Category
        self.create_category_collision()
        output = StringIO()
        with CaptureQueriesContext(connection) as captured:
            call_command("check_release_data", stdout=output)

        self.assertIn("Dados compatíveis", output.getvalue())
        self.assertNotIn("Colisões", output.getvalue())
        self.assert_no_writes(captured)
        for query in captured.captured_queries:
            self.assertNotIn('FROM "accounts_organization"', query["sql"])
            self.assertNotIn('FROM "quotes_category"', query["sql"])

    def test_new_database_without_migration_or_domain_tables_is_supported(self):
        output = StringIO()
        with (
            patch.object(connection.introspection, "table_names", return_value=[]),
            CaptureQueriesContext(connection) as captured,
        ):
            call_command("check_release_data", stdout=output)

        self.assertIn("Dados compatíveis", output.getvalue())
        self.assertEqual(len(captured), 0)
