"""Criação e digestão de tokens opacos de uso único."""

import hashlib
import secrets


def digest_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def new_token() -> str:
    return secrets.token_urlsafe(32)
