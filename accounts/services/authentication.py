"""Limites compartilhados de tentativas de autenticação."""

from __future__ import annotations

from functools import lru_cache

import redis
from django.conf import settings

from accounts.dtos import LoginAttemptDTO, rate_limit_key

# Uma única operação no Redis mantém incremento e expiração indivisíveis.
_CONSUME_SCRIPT = """
local account = redis.call('INCR', KEYS[1])
if account == 1 then redis.call('EXPIRE', KEYS[1], ARGV[1]) end
local origin = redis.call('INCR', KEYS[2])
if origin == 1 then redis.call('EXPIRE', KEYS[2], ARGV[1]) end
return {account, origin}
"""


@lru_cache(maxsize=1)
def _client():
    return redis.Redis.from_url(settings.AUTH_RATE_LIMIT_REDIS_URL)


def _consume(account_key: str, origin_key: str, *, window: int) -> tuple[int, int]:
    account_count, origin_count = _client().eval(
        _CONSUME_SCRIPT, 2, account_key, origin_key, window
    )
    return int(account_count), int(origin_count)


def consume_login_attempt(attempt: LoginAttemptDTO) -> bool:
    """Conte cada envio antes da autenticação e sinalize limites excedidos."""

    account_count, origin_count = _consume(
        attempt.account_key, attempt.origin_key, window=settings.LOGIN_RATE_WINDOW
    )
    return (
        account_count > settings.LOGIN_RATE_LIMIT
        or origin_count > settings.LOGIN_ORIGIN_RATE_LIMIT
    )


def clear_login_failures(attempt: LoginAttemptDTO) -> None:
    """Limpe a conta após sucesso e preserve o limite da origem."""

    _client().delete(attempt.account_key)


def consume_password_reset_attempt(email: str, remote_address: str) -> bool:
    """Limite solicitações por conta e origem sem revelar contas existentes."""

    account_count, origin_count = _consume(
        rate_limit_key("password-reset:account", email.strip().lower()),
        rate_limit_key("password-reset:origin", remote_address),
        window=settings.PASSWORD_RESET_RATE_WINDOW,
    )
    return (
        account_count > settings.PASSWORD_RESET_RATE_LIMIT
        or origin_count > settings.PASSWORD_RESET_ORIGIN_RATE_LIMIT
    )
