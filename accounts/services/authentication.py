"""Regras de limitação de tentativas de autenticação."""

from __future__ import annotations

import hashlib

from django.conf import settings
from django.core.cache import cache

from accounts.dtos import LoginAttemptDTO


def login_is_rate_limited(attempt: LoginAttemptDTO) -> bool:
    """Informe se a origem já excedeu o limite de autenticação."""

    return cache.get(attempt.rate_limit_key, 0) >= settings.LOGIN_RATE_LIMIT


def register_login_failure(attempt: LoginAttemptDTO) -> None:
    """Acumule uma falha pelo período configurado."""

    attempts = cache.get(attempt.rate_limit_key, 0)
    cache.set(
        attempt.rate_limit_key,
        attempts + 1,
        timeout=settings.LOGIN_RATE_WINDOW,
    )


def clear_login_failures(attempt: LoginAttemptDTO) -> None:
    cache.delete(attempt.rate_limit_key)


def consume_password_reset_attempt(email: str) -> bool:
    """Registre a solicitação e informe se o envio deve ser omitido."""

    normalized_email = email.strip().lower()
    email_digest = hashlib.sha256(normalized_email.encode("utf-8")).hexdigest()
    cache_key = f"password-reset-rate:{email_digest}"
    attempts = cache.get(cache_key, 0)
    if attempts >= settings.PASSWORD_RESET_RATE_LIMIT:
        return True
    cache.set(
        cache_key,
        attempts + 1,
        timeout=settings.PASSWORD_RESET_RATE_WINDOW,
    )
    return False
