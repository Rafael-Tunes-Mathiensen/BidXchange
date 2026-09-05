"""Infraestrutura de entrega dos e-mails transacionais."""

from __future__ import annotations

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string


def send_templated_email(
    *,
    subject: str,
    recipient: str,
    template_name: str,
    context: dict,
) -> int:
    """Envie uma mensagem multipart, mantendo texto simples como alternativa."""

    text_body = render_to_string(
        f"accounts/emails/{template_name}.txt", context
    ).strip()
    html_body = render_to_string(f"accounts/emails/{template_name}.html", context)
    message = EmailMultiAlternatives(
        subject=subject,
        body=text_body,
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=[recipient],
    )
    message.attach_alternative(html_body, "text/html")
    return message.send(fail_silently=False)
