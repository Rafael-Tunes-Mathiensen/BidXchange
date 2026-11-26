from datetime import timedelta

from django import forms
from django.utils import timezone

from accounts.models import OrganizationMembership
from bidxchange.models import Category, InternalPoll, Quote

OTHER_UNIT_VALUE = "OTHER"
UNIT_CHOICES = (
    ("unidades", "Unidades"),
    ("caixas", "Caixas"),
    ("pacotes", "Pacotes"),
    ("kits", "Kits"),
    ("pares", "Pares"),
    ("metros", "Metros (m)"),
    ("metros quadrados", "Metros quadrados (m²)"),
    ("metros cúbicos", "Metros cúbicos (m³)"),
    ("quilogramas", "Quilogramas (kg)"),
    ("gramas", "Gramas (g)"),
    ("litros", "Litros (L)"),
    ("mililitros", "Mililitros (mL)"),
    ("horas", "Horas"),
    ("diárias", "Diárias"),
    ("meses", "Meses"),
    ("licenças", "Licenças"),
    (OTHER_UNIT_VALUE, "Outra — informar manualmente"),
)


class QuoteForm(forms.ModelForm):
    """Forme uma cotação com prazos coerentes e escopo objetivo."""

    closes_at = forms.DateTimeField(
        label="Encerramento da cotação",
        widget=forms.DateTimeInput(
            attrs={"type": "datetime-local"},
            format="%Y-%m-%dT%H:%M",
        ),
        input_formats=["%Y-%m-%dT%H:%M"],
    )
    delivery_deadline = forms.DateField(
        label="Prazo limite para entrega do serviço/produto",
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
    )
    unit = forms.ChoiceField(label="Unidade de medida", choices=UNIT_CHOICES)
    unit_custom = forms.CharField(
        label="Outra unidade de medida",
        max_length=30,
        required=False,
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
            "urgency": "Urgência",
            "closes_at": "Encerramento da cotação",
        }
        widgets = {
            "description": forms.Textarea(attrs={"rows": 6}),
            "quantity": forms.NumberInput(attrs={"min": "0.001", "step": "0.001"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        now = timezone.localtime()
        minimum = now + timedelta(hours=1)
        if minimum.second or minimum.microsecond:
            minimum = minimum.replace(second=0, microsecond=0) + timedelta(minutes=1)
        self.fields["closes_at"].widget.attrs.update(
            {
                "min": minimum.strftime("%Y-%m-%dT%H:%M"),
            }
        )
        self.fields[
            "closes_at"
        ].help_text = "O encerramento deve ocorrer pelo menos 1 hora no futuro."
        self.fields["category"].queryset = Category.objects.filter(is_active=True)
        selected_unit = self.initial.get("unit")
        known_units = {value for value, _label in UNIT_CHOICES}
        if selected_unit and selected_unit not in known_units:
            self.initial["unit"] = OTHER_UNIT_VALUE
            self.initial["unit_custom"] = selected_unit

    def clean_closes_at(self):
        closes_at = self.cleaned_data["closes_at"]
        now = timezone.now()
        if closes_at < now + timedelta(hours=1):
            raise forms.ValidationError(
                "O encerramento deve ocorrer pelo menos 1 hora no futuro."
            )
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
        if cleaned_data.get("unit") == OTHER_UNIT_VALUE:
            custom_unit = cleaned_data.get("unit_custom", "").strip()
            if not custom_unit:
                self.add_error(
                    "unit_custom",
                    "Informe a unidade de medida.",
                )
            else:
                cleaned_data["unit"] = custom_unit
        return cleaned_data


class QuoteDeadlineExtensionForm(forms.Form):
    closes_at = forms.DateTimeField(
        label="Novo prazo de recebimento",
        widget=forms.DateTimeInput(attrs={"type": "datetime-local"}),
        input_formats=["%Y-%m-%dT%H:%M"],
    )


class QuoteWizardForm(QuoteForm):
    """Apresente os campos de criação sem mudar as regras da cotação."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        guidance = {
            "title": (
                "Nome da cotação",
                "Use um título curto que identifique o produto ou serviço.",
            ),
            "category": (
                "Categoria",
                "Escolha a opção mais próxima para orientar os fornecedores.",
            ),
            "description": (
                "Descrição e requisitos",
                "Descreva as características, os requisitos obrigatórios e o que "
                "deve estar incluído na proposta, como instalação ou garantia.",
            ),
            "quantity": (
                "Quantidade",
                "Informe o total desejado. Você pode usar até três casas decimais.",
            ),
            "unit": (
                "Unidade de medida",
                "Por exemplo: 10 unidades, 5 caixas ou 20 horas de serviço.",
            ),
            "unit_custom": (
                "Outra unidade de medida",
                "Escreva a unidade por extenso, como bobinas ou atendimentos.",
            ),
            "urgency": (
                "Urgência",
                "A prioridade não altera os prazos informados.",
            ),
            "closes_at": (
                "Receber propostas até",
                "Pelo menos 1 hora no futuro, no horário de Brasília.",
            ),
            "delivery_deadline": (
                "Entrega até",
                "Na mesma data ou após o encerramento das propostas.",
            ),
        }
        for name, (label, help_text) in guidance.items():
            field = self.fields[name]
            field.label = label
            field.help_text = help_text
            field.widget.attrs["aria-describedby"] = (
                f"{self[name].auto_id}_helptext {self[name].auto_id}_errors"
            )
        self.fields["title"].widget.attrs["placeholder"] = (
            "Ex.: notebooks para o laboratório de informática"
        )
        self.fields["description"].widget.attrs["placeholder"] = (
            "Ex.: notebooks com 16 GB de memória, garantia de 12 meses "
            "e entrega incluída."
        )
        self.fields["quantity"].widget.attrs["inputmode"] = "decimal"
        self.fields["description"].widget.attrs["rows"] = 3
        self.fields["category"].empty_label = "Selecione uma categoria"

    def clean_quantity(self):
        quantity = self.cleaned_data["quantity"]
        if quantity <= 0:
            raise forms.ValidationError("Informe uma quantidade maior que zero.")
        return quantity


class PollForm(forms.ModelForm):
    """Valide uma votação e limite participantes à organização ativa."""

    participants = forms.ModelMultipleChoiceField(
        label="Participantes",
        queryset=OrganizationMembership.objects.none(),
        widget=forms.CheckboxSelectMultiple,
        help_text="Selecione as pessoas da equipe que poderão votar.",
    )

    class Meta:
        model = InternalPoll
        fields = ("title", "description", "closes_at", "participants")
        labels = {
            "title": "Título",
            "description": "Descrição",
            "closes_at": "Encerramento",
        }
        widgets = {
            "description": forms.Textarea(attrs={"rows": 4}),
            "closes_at": forms.DateTimeInput(
                attrs={"type": "datetime-local"}, format="%Y-%m-%dT%H:%M"
            ),
        }

    def __init__(self, *args, organization, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["participants"].queryset = (
            organization.memberships.filter(is_active=True, user__is_active=True)
            .select_related("user")
            .order_by("user__full_name", "user__email")
        )

    def clean_closes_at(self):
        closes_at = self.cleaned_data["closes_at"]
        if closes_at <= timezone.now():
            raise forms.ValidationError("O encerramento deve estar no futuro.")
        return closes_at
