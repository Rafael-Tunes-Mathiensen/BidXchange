import re
from decimal import Decimal

from django import forms
from django.utils import timezone

from bidxchange.models import Proposal, SupplierReview


class ProposalAmountInput(forms.TextInput):
    def format_value(self, value):
        if isinstance(value, Decimal):
            return f"R$ {value:,.2f}".translate(str.maketrans({",": ".", ".": ","}))
        return super().format_value(value)


class ProposalAmountField(forms.DecimalField):
    """Aceite reais brasileiros e o decimal canônico dos clientes existentes."""

    def to_python(self, value):
        if isinstance(value, str):
            value = value.strip()
            if "," in value or value.startswith("R$"):
                match = re.fullmatch(
                    r"(?:R\$\s*)?((?:[0-9]{1,3}(?:\.[0-9]{3})+|[0-9]+))(?:,([0-9]{1,2}))?",
                    value,
                )
                if not match:
                    raise forms.ValidationError(
                        "Informe um valor em reais, como R$ 1.234,56.",
                        code="invalid",
                    )
                value = match[1].replace(".", "") + "." + (match[2] or "00")
        return super().to_python(value)


class ProposalForm(forms.ModelForm):
    """Registre condições comerciais válidas para uma cotação aberta."""

    amount = ProposalAmountField(
        label="Valor total",
        min_value=Decimal("0.01"),
        max_digits=14,
        decimal_places=2,
        widget=ProposalAmountInput(
            attrs={"inputmode": "decimal", "placeholder": "R$ 0,00"}
        ),
        help_text="Valor para toda a quantidade solicitada.",
    )

    class Meta:
        model = Proposal
        fields = (
            "amount",
            "delivery_date",
            "payment_terms",
            "brand",
            "notes",
            "issues_tax_document",
        )
        labels = {
            "amount": "Valor total",
            "delivery_date": "Data de entrega",
            "payment_terms": "Condições e detalhes do pagamento",
            "brand": "Marca ou fabricante",
            "notes": "Observações comerciais",
            "issues_tax_document": "Emite documento fiscal",
        }
        widgets = {
            "delivery_date": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "payment_terms": forms.Textarea(attrs={"rows": 2}),
            "notes": forms.Textarea(attrs={"rows": 4}),
        }

    def __init__(self, *args, quote=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.quote = quote
        delivery_widget = self.fields["delivery_date"].widget
        delivery_widget.attrs["min"] = timezone.localdate().isoformat()
        if quote is not None:
            delivery_widget.attrs["max"] = quote.delivery_deadline.isoformat()
            self.fields[
                "delivery_date"
            ].help_text = (
                f"Respeite o prazo limite: {quote.delivery_deadline:%d/%m/%Y}."
            )
        self.fields["payment_terms"].help_text = (
            "Informe como e quando o pagamento será realizado, incluindo prazo, "
            "parcelas ou condições especiais."
        )

    def clean_delivery_date(self):
        delivery_date = self.cleaned_data["delivery_date"]
        if delivery_date < timezone.localdate():
            raise forms.ValidationError("A data de entrega não pode estar no passado.")
        if self.quote and delivery_date > self.quote.delivery_deadline:
            raise forms.ValidationError(
                "A data de entrega deve respeitar o prazo limite da cotação."
            )
        return delivery_date


class SupplierReviewForm(forms.ModelForm):
    class Meta:
        model = SupplierReview
        fields = ("rating", "comment")
        labels = {"rating": "Nota", "comment": "Comentário"}
        widgets = {
            "rating": forms.NumberInput(attrs={"min": 1, "max": 5}),
            "comment": forms.Textarea(attrs={"rows": 4}),
        }
