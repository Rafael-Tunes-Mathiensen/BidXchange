from django import forms

from bidxchange.models import SupportRequest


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
