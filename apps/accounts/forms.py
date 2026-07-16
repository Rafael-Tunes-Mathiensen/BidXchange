"""Formularios seguros para administracao da equipe."""

from django import forms
from django.contrib.auth import get_user_model
from django.db.models import Q

from .models import OrganizationMembership

MANAGEABLE_ROLE_CHOICES = tuple(
    choice
    for choice in OrganizationMembership.Role.choices
    if choice[0] != OrganizationMembership.Role.OWNER
)


class TeamMemberAddForm(forms.Form):
    """Adicione somente contas existentes a uma organizacao."""

    identifier = forms.CharField(
        label="E-mail ou usuário",
        max_length=150,
        help_text="A conta precisa já existir no BidXchange.",
    )
    role = forms.ChoiceField(label="Cargo", choices=MANAGEABLE_ROLE_CHOICES)

    def clean_identifier(self):
        identifier = self.cleaned_data["identifier"].strip()
        user_model = get_user_model()
        user = (
            user_model.objects.filter(
                Q(username__iexact=identifier) | Q(email__iexact=identifier)
            )
            .order_by("username")
            .first()
        )
        if user is None:
            raise forms.ValidationError("Nenhuma conta ativa foi encontrada.")
        if not user.is_active:
            raise forms.ValidationError("Esta conta está desativada.")
        return user


class TeamRoleForm(forms.Form):
    """Limite mudancas de cargo aos papeis que nao sao proprietarios."""

    role = forms.ChoiceField(label="Cargo", choices=MANAGEABLE_ROLE_CHOICES)
