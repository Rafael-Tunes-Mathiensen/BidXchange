"""Infraestrutura de entrega dos e-mails transacionais."""

from __future__ import annotations

from django.template.loader import render_to_string

from accounts.models import EmailOutbox
from accounts.services.outbox import enqueue_email


def send_templated_email(
    *,
    subject: str,
    recipient: str,
    template_name: str,
    context: dict,
) -> EmailOutbox:
    """Enfileire uma mensagem multipart, mantendo texto simples como alternativa.

    Chame dentro da transação que gera o conteúdo: a entrega só acontece após o
    commit e falhas de SMTP não desfazem nem invalidam a operação.
    """

    text_body = render_to_string(
        f"accounts/emails/{template_name}.txt", context
    ).strip()
    html_body = render_to_string(f"accounts/emails/{template_name}.html", context)
    return enqueue_email(
        recipient=recipient,
        subject=subject,
        text_body=text_body,
        html_body=html_body,
    )
