from django import forms
from django.utils import timezone

from apps.accounts.models import OrganizationMembership
from apps.quotes.models import InternalPoll

from .models import SupportRequest


class SupportRequestForm(forms.ModelForm):
    class Meta:
        model = SupportRequest
        fields = ("subject", "description", "response_email")
        labels = {
            "subject": "Assunto",
            "description": "Descrição",
            "response_email": "E-mail para resposta",
        }
        widgets = {"description": forms.Textarea(attrs={"rows": 5})}


class PollForm(forms.ModelForm):
    participants = forms.ModelMultipleChoiceField(
        label="Participantes",
        queryset=OrganizationMembership.objects.none(),
        widget=forms.CheckboxSelectMultiple,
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
            "closes_at": forms.DateTimeInput(attrs={"type": "datetime-local"}),
        }

    def __init__(self, *args, organization, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["participants"].queryset = (
            organization.memberships.filter(is_active=True, user__is_active=True)
            .select_related("user")
            .order_by("user__first_name", "user__username")
        )

    def clean_closes_at(self):
        closes_at = self.cleaned_data["closes_at"]
        if closes_at <= timezone.now():
            raise forms.ValidationError("O encerramento deve estar no futuro.")
        return closes_at
