from datetime import UTC, datetime, timedelta
from decimal import Decimal
from unittest.mock import patch

from django.test import TestCase
from django.utils import timezone

from bidxchange.forms.quotes import OTHER_UNIT_VALUE, QuoteForm, QuoteWizardForm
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

    @patch("bidxchange.forms.quotes.timezone.now")
    def test_closing_requires_at_least_one_hour_in_both_forms(self, now_mock):
        now = datetime(2026, 10, 26, 12, tzinfo=UTC)
        now_mock.return_value = now
        for form_class in (QuoteForm, QuoteWizardForm):
            for minutes, valid in ((59, False), (60, True), (61, True)):
                with self.subTest(form=form_class.__name__, minutes=minutes):
                    form = form_class(
                        data={
                            "title": "Materiais especiais",
                            "category": str(self.category.pk),
                            "description": "Itens para teste.",
                            "quantity": "50",
                            "unit": "unidades",
                            "urgency": "NORMAL",
                            "closes_at": timezone.localtime(
                                now + timedelta(minutes=minutes)
                            ).strftime("%Y-%m-%dT%H:%M"),
                            "delivery_deadline": "2026-10-30",
                        }
                    )
                    self.assertEqual(form.is_valid(), valid, form.errors)
                    if not valid:
                        self.assertIn("1 hora", form.errors["closes_at"][0])

    @patch("bidxchange.forms.quotes.timezone.now")
    def test_closing_has_no_maximum_in_both_forms(self, now_mock):
        now = datetime(2026, 10, 26, 12, tzinfo=UTC)
        now_mock.return_value = now
        for form_class in (QuoteForm, QuoteWizardForm):
            for days in (31, 365):
                with self.subTest(form=form_class.__name__, days=days):
                    closing = timezone.localtime(now + timedelta(days=days))
                    form = form_class(
                        data={
                            "title": "Materiais especiais",
                            "category": str(self.category.pk),
                            "description": "Itens para teste.",
                            "quantity": "50",
                            "unit": "unidades",
                            "urgency": "NORMAL",
                            "closes_at": closing.strftime("%Y-%m-%dT%H:%M"),
                            "delivery_deadline": closing.strftime("%Y-%m-%d"),
                        }
                    )
                    self.assertTrue(form.is_valid(), form.errors)
                    self.assertNotIn("max", form.fields["closes_at"].widget.attrs)

    @patch("bidxchange.forms.quotes.timezone.now")
    def test_minimum_attribute_rounds_up_without_changing_selected_values(
        self, now_mock
    ):
        now_mock.return_value = datetime(2026, 10, 26, 12, 0, 30, tzinfo=UTC)
        selected = datetime(2026, 10, 25, 12, tzinfo=UTC)
        form = QuoteForm(initial={"closes_at": selected})

        self.assertEqual(
            form.fields["closes_at"].widget.attrs["min"], "2026-10-26T10:01"
        )
        self.assertEqual(form.initial["closes_at"], selected)
