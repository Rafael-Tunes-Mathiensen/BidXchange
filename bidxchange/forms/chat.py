from django import forms

from bidxchange.models import Message


class MessageForm(forms.ModelForm):
    class Meta:
        model = Message
        fields = ("content",)
        labels = {"content": "Mensagem"}
        widgets = {
            "content": forms.Textarea(
                attrs={
                    "rows": 3,
                    "maxlength": 4000,
                    "placeholder": "Escreva sua mensagem",
                }
            )
        }

    def clean_content(self):
        content = self.cleaned_data["content"].strip()
        if not content:
            raise forms.ValidationError("Escreva uma mensagem antes de enviar.")
        return content
