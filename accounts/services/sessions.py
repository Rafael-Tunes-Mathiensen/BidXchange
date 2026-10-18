"""Validação de sessões persistidas para conexões de longa duração."""

from importlib import import_module

from django.conf import settings
from django.contrib.auth import (
    BACKEND_SESSION_KEY,
    HASH_SESSION_KEY,
    SESSION_KEY,
    load_backend,
)
from django.utils.crypto import constant_time_compare


def has_current_session(session_key, user_id) -> bool:
    """Releia a sessão sem reutilizar o cache da conexão ou renovar sua validade."""
    if not session_key:
        return False
    store = import_module(settings.SESSION_ENGINE).SessionStore(session_key=session_key)
    session_user_id = store.get(SESSION_KEY)
    backend_path = store.get(BACKEND_SESSION_KEY)
    if str(session_user_id) != str(user_id):
        return False
    if backend_path not in settings.AUTHENTICATION_BACKENDS:
        return False
    user = load_backend(backend_path).get_user(user_id)
    if user is None or not user.is_active or user.is_staff:
        return False
    session_hash = store.get(HASH_SESSION_KEY)
    return bool(session_hash) and any(
        constant_time_compare(session_hash, auth_hash)
        for auth_hash in (
            user.get_session_auth_hash(),
            *user.get_session_auth_fallback_hash(),
        )
    )
