from django import forms

from bidxchange.models import Category, SupportRequest, normalize_multiline
from bidxchange.selectors.reports import REPORT_SUBJECTS, report_status_choices


class AdminReportFilterForm(forms.Form):
    assunto = forms.ChoiceField(
        label="Assunto",
        choices=REPORT_SUBJECTS,
        widget=forms.HiddenInput,
        error_messages={"invalid_choice": "Selecione um assunto disponível."},
    )
    inicio = forms.DateField(
        label="Criado a partir de",
        required=False,
        input_formats=["%Y-%m-%d"],
        widget=forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
    )
    fim = forms.DateField(
        label="Criado até",
        required=False,
        input_formats=["%Y-%m-%d"],
        widget=forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
    )
    situacao = forms.ChoiceField(
        label="Situação atual",
        required=False,
        error_messages={"invalid_choice": "Selecione uma situação deste assunto."},
    )

    def __init__(self, data=None):
        super().__init__(data)
        choices = report_status_choices(self["assunto"].value())
        self.fields["situacao"].choices = (("", "Todas"), *choices)

    def clean(self):
        cleaned_data = super().clean()
        start, end = cleaned_data.get("inicio"), cleaned_data.get("fim")
        if start and end and start > end:
            self.add_error("fim", "A data final deve ser igual ou posterior à inicial.")
        return cleaned_data


class AccountStatusForm(forms.Form):
    ACTIVATE = "activate"
    DEACTIVATE = "deactivate"

    account = forms.UUIDField()
    operation = forms.ChoiceField(
        choices=[(ACTIVATE, "Ativar conta"), (DEACTIVATE, "Desativar conta")]
    )


class SupportRequestForm(forms.ModelForm):
    """Chamado de suporte; fornecedores também podem pedir uma nova categoria."""

    class Meta:
        model = SupportRequest
        fields = (
            "kind",
            "subject",
            "requested_category_name",
            "requested_category_products",
            "description",
            "response_email",
        )
        labels = {
            "kind": "Tipo de solicitação",
            "subject": "Assunto",
            "requested_category_name": "Nome da categoria",
            "requested_category_products": "Produtos da categoria",
            "description": "Descrição",
            "response_email": "E-mail para resposta",
        }
        help_texts = {
            "requested_category_products": (
                "Liste os produtos ou serviços da categoria, um por linha."
            ),
        }
        widgets = {
            "description": forms.Textarea(attrs={"rows": 5}),
            "requested_category_products": forms.Textarea(attrs={"rows": 4}),
        }

    def __init__(self, *args, allow_category_request=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.allow_category_request = allow_category_request
        if not allow_category_request:
            for name in (
                "kind",
                "requested_category_name",
                "requested_category_products",
            ):
                del self.fields[name]
            return
        self.fields["kind"].choices = SupportRequest.Kind.choices
        # Assunto e descrição são derivados do pedido de categoria quando vazios.
        self.fields["subject"].required = False
        self.fields["description"].required = False

    def clean(self):
        cleaned_data = super().clean()
        kind = cleaned_data.get("kind") or SupportRequest.Kind.GENERAL
        cleaned_data["kind"] = kind
        if kind == SupportRequest.Kind.CATEGORY:
            name = (cleaned_data.get("requested_category_name") or "").strip()
            products = normalize_multiline(
                cleaned_data.get("requested_category_products")
            )
            if not name:
                self.add_error(
                    "requested_category_name", "Informe o nome da categoria."
                )
            elif Category.objects.filter(name__iexact=name).exists():
                self.add_error("requested_category_name", "Essa categoria já existe.")
            if not products:
                self.add_error(
                    "requested_category_products",
                    "Informe os produtos que a categoria contém.",
                )
            cleaned_data["requested_category_name"] = name
            cleaned_data["requested_category_products"] = products
            if not cleaned_data.get("subject"):
                cleaned_data["subject"] = f"Adicionar Categoria: {name}"[:150]
            if not cleaned_data.get("description"):
                cleaned_data["description"] = products
        else:
            cleaned_data["requested_category_name"] = ""
            cleaned_data["requested_category_products"] = ""
            for name in ("subject", "description"):
                if not cleaned_data.get(name) and name not in self.errors:
                    self.add_error(name, "Este campo é obrigatório.")
        return cleaned_data


class CategoryRequestReviewForm(forms.Form):
    """Revisão da equipe BidXchange sobre um pedido de nova categoria."""

    APPROVE = "approve"
    REJECT = "reject"

    decision = forms.ChoiceField(
        choices=((APPROVE, "Aprovar"), (REJECT, "Recusar")),
        widget=forms.HiddenInput,
    )
    name = forms.CharField(label="Nome da categoria", max_length=100, required=False)
    products = forms.CharField(
        label="Produtos",
        required=False,
        widget=forms.Textarea(attrs={"rows": 3}),
    )
    reason = forms.CharField(
        label="Mensagem ao fornecedor",
        required=False,
        widget=forms.Textarea(attrs={"rows": 2}),
    )

    def clean(self):
        cleaned_data = super().clean()
        decision = cleaned_data.get("decision")
        cleaned_data["name"] = (cleaned_data.get("name") or "").strip()
        cleaned_data["products"] = normalize_multiline(cleaned_data.get("products"))
        cleaned_data["reason"] = (cleaned_data.get("reason") or "").strip()
        if decision == self.APPROVE and not cleaned_data["name"]:
            self.add_error("name", "Informe o nome da categoria.")
        if decision == self.REJECT and not cleaned_data["reason"]:
            self.add_error("reason", "Explique ao fornecedor o motivo da recusa.")
        return cleaned_data


class SupportAnswerForm(forms.Form):
    """Resposta da equipe BidXchange a um chamado de suporte geral."""

    ANSWER = "answer"
    CLOSE = "close"

    decision = forms.ChoiceField(
        choices=((ANSWER, "Responder"), (CLOSE, "Responder e encerrar")),
        widget=forms.HiddenInput,
    )
    response = forms.CharField(
        label="Resposta ao solicitante",
        widget=forms.Textarea(attrs={"rows": 3}),
    )

    def clean_response(self):
        response = self.cleaned_data["response"].strip()
        if not response:
            raise forms.ValidationError("Escreva a resposta ao solicitante.")
        return response
