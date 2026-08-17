"""Formularios seguros para administracao da equipe."""

from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import (
    AuthenticationForm,
    UserChangeForm,
    UserCreationForm,
)
from django.db import transaction

from .models import Organization, OrganizationMembership

MANAGEABLE_ROLE_CHOICES = (
    (OrganizationMembership.Role.REQUESTER, "Solicitante"),
    (OrganizationMembership.Role.APPROVER, "Aprovador"),
    (OrganizationMembership.Role.MEMBER, "Membro"),
)


def validate_cnpj(value):
    """Normalize e valide os digitos verificadores de um CNPJ."""

    digits = "".join(character for character in value if character.isdigit())
    if len(digits) != 14 or len(set(digits)) == 1:
        raise forms.ValidationError("Informe um CNPJ valido com 14 digitos.")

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
        raise forms.ValidationError("Informe um CNPJ valido.")
    return digits


class OrganizationSignupForm(UserCreationForm):
    """Crie usuario, organizacao e vinculo administrador atomicamente."""

    full_name = forms.CharField(label="Nome completo", max_length=150)
    email = forms.EmailField(label="E-mail do responsavel")
    legal_name = forms.CharField(label="Razao social", max_length=150)
    trade_name = forms.CharField(label="Nome fantasia", max_length=150, required=False)
    cnpj = forms.CharField(label="CNPJ", max_length=18)
    phone = forms.CharField(label="Telefone", max_length=20, required=False)
    address = forms.CharField(label="Endereco", max_length=255)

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

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if get_user_model().objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("Este e-mail ja esta cadastrado.")
        return email

    def clean_cnpj(self):
        cnpj = validate_cnpj(self.cleaned_data["cnpj"])
        if Organization.objects.filter(cnpj=cnpj).exists():
            raise forms.ValidationError("Este CNPJ ja esta cadastrado.")
        return cnpj

    @transaction.atomic
    def save(self, commit=True):
        user = super().save(commit=False)
        user.account_type = (
            get_user_model().AccountType.INSTITUTION
            if self.organization_kind == Organization.Kind.INSTITUTION
            else get_user_model().AccountType.SUPPLIER
        )
        user.is_active = False
        if not commit:
            return user

        user.save()
        organization = Organization.objects.create(
            kind=self.organization_kind,
            legal_name=self.cleaned_data["legal_name"],
            trade_name=self.cleaned_data["trade_name"],
            cnpj=self.cleaned_data["cnpj"],
            email=self.cleaned_data["email"],
            phone=self.cleaned_data["phone"],
            address=self.cleaned_data["address"],
        )
        OrganizationMembership.objects.create(
            organization=organization,
            user=user,
            role=OrganizationMembership.Role.OWNER,
        )
        return user


class EmailAuthenticationForm(AuthenticationForm):
    """Apresente e valide o identificador de acesso como e-mail."""

    username = forms.EmailField(
        label="E-mail",
        widget=forms.EmailInput(attrs={"autofocus": True, "autocomplete": "email"}),
    )


class EmailVerificationResendForm(forms.Form):
    """Valide o endereco sem revelar o estado da conta correspondente."""

    email = forms.EmailField(max_length=254)

    def clean_email(self):
        return self.cleaned_data["email"].strip().lower()


class AdminUserCreationForm(UserCreationForm):
    class Meta:
        model = get_user_model()
        fields = ("email", "full_name", "account_type")


class AdminUserChangeForm(UserChangeForm):
    class Meta:
        model = get_user_model()
        fields = "__all__"


class OrganizationProfileForm(forms.ModelForm):
    """Atualize os dados operacionais da organizacao sem alterar seu CNPJ."""

    class Meta:
        model = Organization
        fields = ("legal_name", "trade_name", "email", "phone", "address")
        labels = {
            "legal_name": "Razao social",
            "trade_name": "Nome fantasia",
            "email": "E-mail principal",
            "phone": "Telefone",
            "address": "Endereco",
        }


class TeamMemberAddForm(forms.Form):
    """Convide um e-mail, exista ou nao uma conta para ele."""

    identifier = forms.EmailField(
        label="E-mail",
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
                raise forms.ValidationError("Este e-mail ja faz parte da equipe.")
        return identifier


class InvitationSignupForm(UserCreationForm):
    """Colete somente os dados necessarios para aceitar um convite."""

    full_name = forms.CharField(label="Nome completo", max_length=150)

    class Meta(UserCreationForm.Meta):
        model = get_user_model()
        fields = ("full_name", "password1", "password2")


class TeamRoleForm(forms.Form):
    """Limite mudancas de cargo aos papeis que nao sao proprietarios."""

    role = forms.ChoiceField(label="Cargo", choices=MANAGEABLE_ROLE_CHOICES)
