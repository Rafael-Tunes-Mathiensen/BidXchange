from importlib import import_module

from django.apps import apps
from django.db import connection
from django.test import TestCase

from bidxchange.models import Category

restore = import_module("bidxchange.migrations.0012_restore_default_categories")


class RestoreDefaultCategoriesTests(TestCase):
    def run_restore(self):
        with connection.schema_editor() as schema_editor:
            restore.restore_default_categories(apps, schema_editor)

    def test_recreates_the_default_catalog_after_a_wipe(self):
        Category.objects.all().delete()

        self.run_restore()

        self.assertQuerySetEqual(
            Category.objects.order_by("slug").values_list("slug", flat=True),
            sorted(slug for _name, slug in restore.DEFAULT_CATEGORIES),
        )
        self.assertTrue(Category.objects.filter(is_active=True).exists())

    def test_keeps_existing_categories_untouched(self):
        Category.objects.all().delete()
        custom = Category.objects.create(
            name="TECNOLOGIA", slug="ti", description="Personalizada", is_active=False
        )
        Category.objects.create(name="Serviços gerais", slug="servicos")

        self.run_restore()
        self.run_restore()

        custom.refresh_from_db()
        self.assertEqual(custom.description, "Personalizada")
        self.assertFalse(custom.is_active)
        self.assertFalse(Category.objects.filter(slug="tecnologia").exists())
        self.assertEqual(Category.objects.get(slug="servicos").name, "Serviços gerais")
        self.assertEqual(Category.objects.count(), len(restore.DEFAULT_CATEGORIES))
