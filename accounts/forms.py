"""Formulários seguros para administração da equipe."""

import phonenumbers
from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import (
    AuthenticationForm,
    PasswordResetForm,
    UserChangeForm,
    UserCreationForm,
)
from django.template.loader import render_to_string

from accounts.services.outbox import enqueue_email
from bidxchange.models import Category

from .address import (
    ADDRESS_FIELDS,
    BRAZIL_STATES,
    format_address,
    normalize_postal_code,
)
from .models import Organization, OrganizationMembership, TeamInvitation

MANAGEABLE_ROLE_CHOICES = (
    (OrganizationMembership.Role.REQUESTER, "Solicitante"),
    (OrganizationMembership.Role.APPROVER, "Aprovador"),
    (OrganizationMembership.Role.MEMBER, "Membro"),
)


def validate_cnpj(value):
    """Normalize e valide os dígitos verificadores de um CNPJ."""

    digits = "".join(character for character in value if character.isdigit())
    if len(digits) != 14 or len(set(digits)) == 1:
        raise forms.ValidationError("Informe um CNPJ válido com 14 dígitos.")

    def check_digit(base, weights):
        remainder = (
            sum(
                int(digit) * weight for digit, weight in zip(base, weights, strict=True)
            )
            % 11
        )
        return "0" if remainder < 2 else str(11 - remainder)

    first = check_digit(digits[:12], (5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2))
    second = check_digit(
        digits[:12] + first,
        (6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2),
    )
    if digits[-2:] != first + second:
        raise forms.ValidationError("Informe um CNPJ válido.")
    return digits


def normalize_phone(value: str) -> str:
    """Valide e normalize um telefone internacional para E.164."""

    if not value.startswith("+"):
        raise forms.ValidationError("Informe um telefone válido.")

    try:
        parsed_phone = phonenumbers.parse(value, None)
    except phonenumbers.NumberParseException:
        raise forms.ValidationError("Informe um telefone válido.") from None

    if not phonenumbers.is_valid_number(parsed_phone):
        raise forms.ValidationError("Informe um telefone válido.")

    return phonenumbers.format_number(
        parsed_phone,
        phonenumbers.PhoneNumberFormat.E164,
    )


class AddressForm(forms.Form):
    postal_code = forms.CharField(
        label="CEP",
        max_length=9,
        validators=[normalize_postal_code],
        widget=forms.TextInput(
            attrs={
                "data-input-mask": "cep",
                "inputmode": "numeric",
                "autocomplete": "postal-code",
                "placeholder": "01001-000",
            }
        ),
    )
    street = forms.CharField(
        label="Logradouro",
        max_length=150,
        widget=forms.TextInput(attrs={"autocomplete": "address-line1"}),
    )
    number = forms.CharField(
        label="Número", max_length=20, help_text="Se não houver número, informe S/N."
    )
    complement = forms.CharField(
        label="Complemento",
        max_length=100,
        required=False,
        widget=forms.TextInput(attrs={"autocomplete": "address-line2"}),
    )
    district = forms.CharField(label="Bairro", max_length=100)
    city = forms.CharField(
        label="Cidade",
        max_length=100,
        widget=forms.TextInput(attrs={"autocomplete": "address-level2"}),
    )
    state = forms.ChoiceField(
        label="UF",
        choices=[("", "Selecione a UF")] + [(uf, uf) for uf in BRAZIL_STATES],
        widget=forms.Select(attrs={"autocomplete": "address-level1"}),
    )

    def clean_postal_code(self):
        value = self.cleaned_data["postal_code"]
        return normalize_postal_code(value) if value else ""


SUPPLIER_CATEGORY_FIELDS = (
    "supplier_categories",
    "has_other_supplier_category",
    "other_supplier_category",
)


class SupplierCategoriesFormMixin(forms.Form):
    """Colete as categorias atendidas por um fornecedor, com opção livre."""

    supplier_categories = forms.ModelMultipleChoiceField(
        label="Categorias de produtos e serviços",
        queryset=Category.objects.none(),
        required=False,
        widget=forms.CheckboxSelectMultiple(attrs={"class": "form-check-input"}),
    )
    has_other_supplier_category = forms.BooleanField(
        label="Outros",
        required=False,
        widget=forms.CheckboxInput(
            attrs={"class": "form-check-input", "data-supplier-other-toggle": ""}
        ),
    )
    other_supplier_category = forms.CharField(
        label="Descreva o que sua empresa oferece",
        max_length=Organization._meta.get_field("other_supplier_category").max_length,
        required=False,
        widget=forms.TextInput(
            attrs={
                "placeholder": "Ex.: instrumentos musicais",
                "data-supplier-other": "",
            }
        ),
    )

    def setup_supplier_category_fields(self, *, enabled: bool):
        if not enabled:
            for name in SUPPLIER_CATEGORY_FIELDS:
                self.fields.pop(name, None)
            return
        self.fields["supplier_categories"].queryset = Category.objects.filter(
            is_active=True
        )

    @property
    def has_supplier_categories(self) -> bool:
        return "supplier_categories" in self.fields

    @property
    def organization_fields(self):
        """Campos cadastrais, sem a seção de categorias renderizada à parte."""

        return [field for field in self if field.name not in SUPPLIER_CATEGORY_FIELDS]

    def clean(self):
        data = super().clean()
        if not self.has_supplier_categories:
            return data
        has_other = bool(data.get("has_other_supplier_category"))
        other = (data.get("other_supplier_category") or "").strip() if has_other else ""
        data["other_supplier_category"] = other
        if has_other and not other and "other_supplier_category" not in self.errors:
            self.add_error(
                "other_supplier_category",
                "Descreva o produto ou serviço que sua empresa oferece.",
            )
        if (
            not data.get("supplier_categories")
            and not has_other
            and "supplier_categories" not in self.errors
        ):
            self.add_error(
                "supplier_categories",
                "Selecione ao menos uma categoria ou descreva outra em Outros.",
            )
        return data


class OrganizationSignupForm(
    SupplierCategoriesFormMixin, AddressForm, UserCreationForm
):
    """Valide os dados necessários para cadastrar uma organização."""

    PENDING_EMAIL_ERROR_CODE = "pending_email_verification"
    PENDING_EMAIL_MESSAGE = (
        "Esta conta já foi criada, mas o e-mail ainda não foi verificado. "
        "Confirme o endereço para continuar."
    )

    full_name = forms.CharField(
        label="Nome completo",
        max_length=get_user_model()._meta.get_field("full_name").max_length,
    )
    email = forms.EmailField(
        label="E-mail do responsável",
        max_length=min(
            get_user_model()._meta.get_field("email").max_length,
            Organization._meta.get_field("email").max_length,
        ),
    )
    legal_name = forms.CharField(
        label="Razão social",
        max_length=Organization._meta.get_field("legal_name").max_length,
    )
    trade_name = forms.CharField(
        label="Nome fantasia",
        max_length=Organization._meta.get_field("trade_name").max_length,
        required=False,
    )
    cnpj = forms.CharField(label="CNPJ", max_length=18)
    phone = forms.CharField(
        label="Telefone",
        max_length=Organization._meta.get_field("phone").max_length,
        required=True,
    )
    terms_accepted = forms.BooleanField(
        label="Li e aceito os Termos de Uso e a Política de Privacidade.",
        error_messages={
            "required": (
                "Você precisa aceitar os Termos de Uso e a Política de "
                "Privacidade para criar a conta."
            )
        },
    )

    class Meta(UserCreationForm.Meta):
        model = get_user_model()
        fields = (
            "full_name",
            "email",
            "legal_name",
            "trade_name",
            "cnpj",
            "phone",
            *ADDRESS_FIELDS,
            *SUPPLIER_CATEGORY_FIELDS,
            "password1",
            "password2",
            "terms_accepted",
        )

    def __init__(self, *args, organization_kind, **kwargs):
        super().__init__(*args, **kwargs)
        self.organization_kind = organization_kind
        self.setup_supplier_category_fields(
            enabled=organization_kind == Organization.Kind.SUPPLIER
        )
        for field in self.fields.values():
            field.widget.attrs.pop("autofocus", None)
        self.fields["full_name"].widget.attrs.update(
            {"autofocus": True, "autocomplete": "name"}
        )
        self.fields["email"].widget.attrs.setdefault("autocomplete", "email")
        self.fields["legal_name"].widget.attrs.setdefault(
            "autocomplete", "organization"
        )
        self.fields["trade_name"].widget.attrs.setdefault(
            "autocomplete", "organization"
        )
        self.fields["cnpj"].widget.attrs.update(
            {
                "data-input-mask": "cnpj",
                "inputmode": "numeric",
            }
        )
        self.fields["phone"].widget.attrs.update(
            {
                "autocomplete": "tel",
                "data-country-phone": "true",
                "inputmode": "tel",
            }
        )
        self.fields["password1"].widget.attrs.setdefault("autocomplete", "new-password")
        self.fields["password2"].widget.attrs.setdefault("autocomplete", "new-password")
        # As regras continuam no servidor; a interface mostra somente erros ativos.
        self.fields["password1"].help_text = ""
        self.fields["password2"].help_text = ""

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        existing_user = (
            get_user_model()
            .objects.filter(email__iexact=email)
            .only("is_active", "email_verified_at")
            .first()
        )
        if existing_user is None:
            return email
        if not existing_user.is_active and existing_user.email_verified_at is None:
            raise forms.ValidationError(
                self.PENDING_EMAIL_MESSAGE,
                code=self.PENDING_EMAIL_ERROR_CODE,
            )
        raise forms.ValidationError("Este e-mail já está cadastrado.")

    def clean_cnpj(self):
        cnpj = validate_cnpj(self.cleaned_data["cnpj"])
        if Organization.objects.filter(cnpj=cnpj).exists():
            raise forms.ValidationError("Este CNPJ já está cadastrado.")
        return cnpj

    def clean_phone(self):
        phone = self.cleaned_data["phone"].strip()
        return normalize_phone(phone)


class EmailAuthenticationForm(AuthenticationForm):
    """Apresente e valide o identificador de acesso como e-mail."""

    username = forms.EmailField(
        label="E-mail",
        max_length=get_user_model()._meta.get_field("email").max_length,
        widget=forms.EmailInput(attrs={"autofocus": True, "autocomplete": "email"}),
    )


class OutboxPasswordResetForm(PasswordResetForm):
    """Enfileire o e-mail de recuperação em vez de enviá-lo de forma síncrona."""

    def send_mail(
        self,
        subject_template_name,
        email_template_name,
        context,
        from_email,
        to_email,
        html_email_template_name=None,
    ):
        subject = "".join(render_to_string(subject_template_name, context).splitlines())
        html_body = (
            render_to_string(html_email_template_name, context)
            if html_email_template_name
            else ""
        )
        enqueue_email(
            recipient=to_email,
            subject=subject,
            text_body=render_to_string(email_template_name, context),
            html_body=html_body,
        )


class EmailVerificationResendForm(forms.Form):
    """Valide o endereço sem revelar o estado da conta correspondente."""

    email = forms.EmailField(
        max_length=get_user_model()._meta.get_field("email").max_length
    )

    def clean_email(self):
        return self.cleaned_data["email"].strip().lower()


class AdminUserCreationForm(UserCreationForm):
    class Meta:
        model = get_user_model()
        fields = ("email", "full_name")


class AdminUserChangeForm(UserChangeForm):
    class Meta:
        model = get_user_model()
        fields = "__all__"


class OrganizationProfileForm(
    SupplierCategoriesFormMixin, AddressForm, forms.ModelForm
):
    """Atualize os dados operacionais da organização sem alterar seu CNPJ."""

    class Meta:
        model = Organization
        fields = (
            "legal_name",
            "trade_name",
            "email",
            "phone",
            "address",
            *ADDRESS_FIELDS,
        )
        labels = {
            "legal_name": "Razão social",
            "trade_name": "Nome fantasia",
            "email": "E-mail principal",
            "phone": "Telefone",
            "address": "Endereço",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.order_fields(self.Meta.fields)
        is_supplier = self.instance.kind == Organization.Kind.SUPPLIER
        self.setup_supplier_category_fields(enabled=is_supplier)
        if is_supplier:
            self.initial.setdefault(
                "supplier_categories",
                list(
                    self.instance.supplier_categories.values_list(
                        "category_id", flat=True
                    )
                ),
            )
            self.initial.setdefault(
                "has_other_supplier_category",
                bool(self.instance.other_supplier_category),
            )
            self.initial.setdefault(
                "other_supplier_category", self.instance.other_supplier_category
            )
        for name in ADDRESS_FIELDS:
            self.fields[name].required = (
                bool(self.instance.postal_code) and name != "complement"
            )
        if self.instance.postal_code:
            self.fields["address"].disabled = True
            self.fields[
                "address"
            ].help_text = "Resumo atualizado a partir dos campos de endereço abaixo."
        else:
            self.fields[
                "postal_code"
            ].help_text = (
                "Para atualizar o endereço antigo, preencha todos os campos abaixo."
            )
        self.fields[
            "email"
        ].help_text = "A troca só entra em vigor após a confirmação no novo endereço."

    def clean_email(self):
        return self.cleaned_data["email"].strip().lower()

    def clean_phone(self):
        return normalize_phone(self.cleaned_data["phone"].strip())

    def clean(self):
        data = super().clean()
        if self.instance.postal_code or any(data.get(name) for name in ADDRESS_FIELDS):
            for name in ADDRESS_FIELDS:
                if (
                    name != "complement"
                    and not data.get(name)
                    and name not in self.errors
                ):
                    self.add_error(
                        name, "Este campo é obrigatório para atualizar o endereço."
                    )
            if not any(name in self.errors for name in ADDRESS_FIELDS):
                data["address"] = format_address(data)
        return data


class TeamMemberAddForm(forms.Form):
    """Convide um e-mail, exista ou não uma conta para ele."""

    identifier = forms.EmailField(
        label="E-mail",
        max_length=TeamInvitation._meta.get_field("email").max_length,
        help_text="Enviaremos um convite seguro para este endereço.",
    )
    role = forms.ChoiceField(
        label="Cargo",
        choices=MANAGEABLE_ROLE_CHOICES,
        help_text="Define o que a pessoa pode fazer nesta organização.",
    )

    def __init__(self, *args, organization=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.organization = organization

    def clean_identifier(self):
        identifier = self.cleaned_data["identifier"].strip().lower()
        if self.organization:
            already_active = OrganizationMembership.objects.filter(
                organization=self.organization,
                user__email__iexact=identifier,
                is_active=True,
            ).exists()
            if already_active:
                raise forms.ValidationError("Este e-mail já faz parte da equipe.")
        return identifier


class InvitationSignupForm(UserCreationForm):
    """Colete somente os dados necessários para aceitar um convite."""

    full_name = forms.CharField(label="Nome completo", max_length=150)

    class Meta(UserCreationForm.Meta):
        model = get_user_model()
        fields = ("full_name", "password1", "password2")


class TeamRoleForm(forms.Form):
    """Limite mudanças de cargo aos papéis que não são proprietários."""

    role = forms.ChoiceField(label="Cargo", choices=MANAGEABLE_ROLE_CHOICES)
