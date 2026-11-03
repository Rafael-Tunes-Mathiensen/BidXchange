"""Fila durável de e-mails transacionais com retentativas."""

from __future__ import annotations

import logging
from datetime import timedelta

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.db import transaction
from django.utils import timezone

from accounts.models import EmailOutbox

logger = logging.getLogger(__name__)

RETENTION = timedelta(days=7)
MAX_BACKOFF = timedelta(hours=1)


def enqueue_email(
    *, recipient: str, subject: str, text_body: str, html_body: str = ""
) -> EmailOutbox:
    """Grave a mensagem na transação atual e tente entregá-la após o commit.

    A mensagem só existe se a operação de origem for confirmada. Se a entrega
    imediata falhar, o registro continua pendente para ``deliver_pending_emails``.
    """

    message = EmailOutbox.objects.create(
        recipient=recipient,
        subject=subject,
        text_body=text_body,
        html_body=html_body,
        next_attempt_at=timezone.now(),
    )
    _after_commit(lambda: deliver_pending_emails(limit=1, only_id=message.pk))
    return message


def _after_commit(callback) -> None:
    transaction.on_commit(callback, robust=True)


def _claim(*, limit: int, only_id, now) -> list[EmailOutbox]:
    """Reserve mensagens vencidas; o arrendamento evita envio concorrente."""

    with transaction.atomic():
        queryset = (
            EmailOutbox.objects.select_for_update(skip_locked=True)
            .filter(status=EmailOutbox.Status.PENDING, next_attempt_at__lte=now)
            .exclude(locked_until__gt=now)
        )
        if only_id is not None:
            queryset = queryset.filter(pk=only_id)
        claimed = list(queryset.order_by("created_at")[:limit])
        lease = now + timedelta(seconds=settings.EMAIL_OUTBOX_LEASE_SECONDS)
        for message in claimed:
            message.attempts += 1
            message.locked_until = lease
            message.save(update_fields=["attempts", "locked_until", "updated_at"])
    return claimed


def _send(message: EmailOutbox) -> None:
    email = EmailMultiAlternatives(
        subject=message.subject,
        body=message.text_body,
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=[message.recipient],
        # O mesmo Message-ID nas retentativas permite deduplicar a entrega.
        headers={"Message-ID": f"<{message.pk}@bidxchange>"},
    )
    if message.html_body:
        email.attach_alternative(message.html_body, "text/html")
    email.send(fail_silently=False)


def deliver_pending_emails(*, limit: int = 20, only_id=None, now=None) -> int:
    """Entregue as mensagens vencidas e retorne quantas foram enviadas."""

    now = now or timezone.now()
    sent = 0
    for message in _claim(limit=limit, only_id=only_id, now=now):
        try:
            _send(message)
        except Exception as exc:
            logger.warning(
                "Falha ao enviar e-mail %s (tentativa %s): %s",
                message.pk,
                message.attempts,
                type(exc).__name__,
            )
            _record_failure(message, exc)
            continue
        # O conteúdo pode ter links de uso único; não o retenha após o envio.
        EmailOutbox.objects.filter(pk=message.pk).update(
            status=EmailOutbox.Status.SENT,
            sent_at=timezone.now(),
            locked_until=None,
            last_error="",
            text_body="",
            html_body="",
        )
        sent += 1
    return sent


def _record_failure(message: EmailOutbox, exc: Exception) -> None:
    backoff = min(timedelta(seconds=30 * 2**message.attempts), MAX_BACKOFF)
    values = {
        "locked_until": None,
        "last_error": f"{type(exc).__name__}: {exc}"[:255],
        "next_attempt_at": timezone.now() + backoff,
    }
    if message.attempts >= settings.EMAIL_OUTBOX_MAX_ATTEMPTS:
        values.update(status=EmailOutbox.Status.FAILED, text_body="", html_body="")
    EmailOutbox.objects.filter(pk=message.pk).update(**values)


def purge_finished_emails(*, now=None) -> int:
    cutoff = (now or timezone.now()) - RETENTION
    deleted, _ = EmailOutbox.objects.filter(
        status__in=[EmailOutbox.Status.SENT, EmailOutbox.Status.FAILED],
        updated_at__lte=cutoff,
    ).delete()
    return deleted
