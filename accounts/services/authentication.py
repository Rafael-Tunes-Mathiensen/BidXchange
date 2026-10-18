"""Limites atômicos de autenticação compartilhados pelo PostgreSQL."""

from __future__ import annotations

import hashlib
import logging
from datetime import timedelta

from django.conf import settings
from django.db import DatabaseError, transaction
from django.utils import timezone

from accounts.dtos import LoginAttemptDTO
from accounts.models import AuthenticationRateLimit

logger = logging.getLogger(__name__)


def _consume_attempt(key: str, limit: int, window: int) -> bool:
    """Reserve uma tentativa; True bloqueia, inclusive se o banco falhar."""
    if limit <= 0 or window <= 0:
        return True
    try:
        with transaction.atomic():
            counter, _ = (
                AuthenticationRateLimit.objects.select_for_update().get_or_create(
                    key=key,
                    defaults={"expires_at": timezone.now() + timedelta(seconds=window)},
                )
            )
            now = timezone.now()
            if counter.expires_at <= now:
                counter.attempts = 0
                counter.expires_at = now + timedelta(seconds=window)
            if counter.attempts >= limit:
                return True
            counter.attempts += 1
            counter.save(update_fields=["attempts", "expires_at"])
        return False
    except DatabaseError:
        logger.error("Persistência do limite de autenticação indisponível.")
        return True


def consume_login_attempt(attempt: LoginAttemptDTO) -> bool:
    """Reserve a tentativa antes de verificar credenciais."""
    return _consume_attempt(
        attempt.rate_limit_key, settings.LOGIN_RATE_LIMIT, settings.LOGIN_RATE_WINDOW
    )


def clear_login_failures(attempt: LoginAttemptDTO) -> None:
    """Limpe após sucesso; falhas preservam o limite já reservado."""
    try:
        with transaction.atomic():
            AuthenticationRateLimit.objects.filter(key=attempt.rate_limit_key).delete()
    except DatabaseError:
        logger.error("Não foi possível limpar o limite de autenticação.")


def consume_password_reset_attempt(email: str) -> bool:
    """Registre a solicitação e informe se o envio deve ser omitido."""

    email_digest = hashlib.sha256(email.strip().lower().encode("utf-8")).hexdigest()
    return _consume_attempt(
        f"password-reset-rate:{email_digest}",
        settings.PASSWORD_RESET_RATE_LIMIT,
        settings.PASSWORD_RESET_RATE_WINDOW,
    )
