"""Formulários seguros para administração da equipe."""

import phonenumbers
from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import (
    AuthenticationForm,
    UserChangeForm,
    UserCreationForm,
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


class OrganizationSignupForm(UserCreationForm):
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
    address = forms.CharField(
        label="Endereço",
        max_length=Organization._meta.get_field("address").max_length,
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
            "address",
            "password1",
            "password2",
            "terms_accepted",
        )

    def __init__(self, *args, organization_kind, **kwargs):
        super().__init__(*args, **kwargs)
        self.organization_kind = organization_kind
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
        self.fields["address"].widget.attrs.update(
            {
                "autocomplete": "street-address",
                "placeholder": "Rua Alvorada, 254",
            }
        )
        self.fields["password1"].widget.attrs.setdefault("autocomplete", "new-password")
        self.fields["password2"].widget.attrs.setdefault("autocomplete", "new-password")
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


class OrganizationProfileForm(forms.ModelForm):
    """Atualize os dados operacionais da organização sem alterar seu CNPJ."""

    class Meta:
        model = Organization
        fields = ("legal_name", "trade_name", "email", "phone", "address")
        labels = {
            "legal_name": "Razão social",
            "trade_name": "Nome fantasia",
            "email": "E-mail principal",
            "phone": "Telefone",
            "address": "Endereço",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields[
            "email"
        ].help_text = "A troca só entra em vigor após a confirmação no novo endereço."

    def clean_email(self):
        return self.cleaned_data["email"].strip().lower()

    def clean_phone(self):
        return normalize_phone(self.cleaned_data["phone"].strip())


class TeamMemberAddForm(forms.Form):
    """Convide um e-mail, exista ou não uma conta para ele."""

    identifier = forms.EmailField(
        label="E-mail",
        max_length=TeamInvitation._meta.get_field("email").max_length,
        help_text="Enviaremos um convite seguro para este endereço.",
    )
    role = forms.ChoiceField(label="Cargo", choices=MANAGEABLE_ROLE_CHOICES)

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
