from datetime import timedelta
from decimal import Decimal
from types import SimpleNamespace

from django.test import TestCase
from django.utils import timezone

from bidxchange.forms.proposals import ProposalForm


class ProposalAmountTests(TestCase):
    def form(self, amount):
        deadline = timezone.localdate() + timedelta(days=3)
        return ProposalForm(
            {
                "amount": amount,
                "delivery_date": deadline.isoformat(),
                "payment_terms": "30 dias após a entrega",
            },
            quote=SimpleNamespace(delivery_deadline=deadline),
        )

    def test_accepts_brazilian_and_existing_canonical_amounts_exactly(self):
        for value, expected in (
            ("R$ 1.234,56", "1234.56"),
            ("R$\u00a01.234,56", "1234.56"),
            ("1.234,56", "1234.56"),
            ("1234,56", "1234.56"),
            ("1234.56", "1234.56"),
            ("1234", "1234"),
            ("R$ 0,01", "0.01"),
            ("R$ 999.999.999.999,99", "999999999999.99"),
        ):
            with self.subTest(value=value):
                form = self.form(value)
                self.assertTrue(form.is_valid(), form.errors)
                self.assertEqual(form.cleaned_data["amount"], Decimal(expected))

    def test_rejects_nonpositive_malformed_and_out_of_range_amounts(self):
        for value in (
            "0",
            "R$ 0,00",
            "-1",
            "R$ -1,00",
            "1.23,45",
            "1,234.56",
            "NaN",
            "Infinity",
            "R$ 1.000.000.000.000,00",
            "1,234",
            "abc",
            "",
        ):
            with self.subTest(value=value):
                form = self.form(value)
                self.assertFalse(form.is_valid())
                self.assertIn("amount", form.errors)

    def test_formats_initial_decimal_without_changing_numeric_value(self):
        form = ProposalForm(initial={"amount": Decimal("1234.56")})
        self.assertIn('value="R$ 1.234,56"', str(form["amount"]))
        self.assertIn('inputmode="decimal"', str(form["amount"]))
