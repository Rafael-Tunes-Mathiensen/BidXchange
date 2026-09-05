from django import forms
from django.utils import timezone

from bidxchange.models import Proposal, SupplierReview


class ProposalForm(forms.ModelForm):
    """Registre condições comerciais válidas para uma cotação aberta."""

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
            "amount": forms.NumberInput(attrs={"min": "0.01", "step": "0.01"}),
            "delivery_date": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "notes": forms.Textarea(attrs={"rows": 4}),
        }

    def __init__(self, *args, quote=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.quote = quote
        delivery_widget = self.fields["delivery_date"].widget
        delivery_widget.attrs["min"] = timezone.localdate().isoformat()
        if quote is not None:
            delivery_widget.attrs["max"] = quote.delivery_deadline.isoformat()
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
