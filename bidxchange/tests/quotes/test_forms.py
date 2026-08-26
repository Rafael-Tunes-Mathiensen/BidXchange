from datetime import timedelta
from decimal import Decimal

from django.test import TestCase
from django.utils import timezone

from bidxchange.forms.quotes import OTHER_UNIT_VALUE, QuoteForm
from bidxchange.models import Category
from bidxchange.quote_presentation import format_quantity


class QuoteFormTests(TestCase):
    def setUp(self):
        self.category = Category.objects.create(name="Materiais", slug="materiais")

    def test_custom_unit_is_saved_as_the_unit_value(self):
        now = timezone.localtime()
        form = QuoteForm(
            data={
                "title": "Materiais especiais",
                "category": str(self.category.pk),
                "description": "Itens para teste.",
                "quantity": "50",
                "unit": OTHER_UNIT_VALUE,
                "unit_custom": "bobinas",
                "urgency": "NORMAL",
                "closes_at": (now + timedelta(days=2)).strftime("%Y-%m-%dT%H:%M"),
                "delivery_deadline": (now + timedelta(days=3)).strftime("%Y-%m-%d"),
            }
        )

        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data["unit"], "bobinas")

    def test_quantity_display_omits_decorative_decimal_zeros(self):
        self.assertEqual(format_quantity(Decimal("50.000"), "unidades"), "50 unidades")
        self.assertEqual(format_quantity(Decimal("1.500"), "litros"), "1,5 litros")
