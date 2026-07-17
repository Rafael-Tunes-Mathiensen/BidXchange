from datetime import timedelta

from django import forms
from django.utils import timezone

from .models import Category, Quote


class QuoteForm(forms.ModelForm):
    """Forme uma cotacao com prazos coerentes e escopo objetivo."""

    closes_at = forms.DateTimeField(
        label="Encerramento",
        widget=forms.DateTimeInput(
            attrs={"type": "datetime-local"},
            format="%Y-%m-%dT%H:%M",
        ),
        input_formats=["%Y-%m-%dT%H:%M"],
    )
    delivery_deadline = forms.DateField(
        label="Data limite de entrega",
        widget=forms.DateInput(attrs={"type": "date"}),
    )

    class Meta:
        model = Quote
        fields = (
            "title",
            "category",
            "description",
            "quantity",
            "unit",
            "urgency",
            "closes_at",
            "delivery_deadline",
        )
        labels = {
            "title": "Título da cotação",
            "category": "Categoria",
            "description": "Descrição e requisitos",
            "quantity": "Quantidade",
            "unit": "Unidade de medida",
            "urgency": "Urgência",
        }
        widgets = {
            "description": forms.Textarea(attrs={"rows": 6}),
            "quantity": forms.NumberInput(attrs={"min": "0.001", "step": "0.001"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["category"].queryset = Category.objects.filter(is_active=True)

    def clean_closes_at(self):
        closes_at = self.cleaned_data["closes_at"]
        now = timezone.now()
        if closes_at <= now + timedelta(minutes=5):
            raise forms.ValidationError(
                "O encerramento deve ocorrer pelo menos 5 minutos no futuro."
            )
        if closes_at > now + timedelta(days=30):
            raise forms.ValidationError("O prazo máximo da cotação é de 30 dias.")
        return closes_at

    def clean(self):
        cleaned_data = super().clean()
        closes_at = cleaned_data.get("closes_at")
        delivery_deadline = cleaned_data.get("delivery_deadline")
        if closes_at and delivery_deadline and delivery_deadline < closes_at.date():
            self.add_error(
                "delivery_deadline",
                "A entrega não pode ocorrer antes do encerramento da cotação.",
            )
        return cleaned_data
