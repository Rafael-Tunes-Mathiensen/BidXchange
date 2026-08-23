"""Configurações de produção seguras e independentes de provedor."""

import os
from urllib.parse import parse_qs, urlparse

from django.core.exceptions import ImproperlyConfigured

from .base import *  # noqa: F403
from .base import dj_database_url, env_bool, env_int, env_list


def required_env(name: str) -> str:
    """Exija configurações sensíveis ou essenciais em produção."""
    value = os.getenv(name, "").strip()
    if not value:
        raise ImproperlyConfigured(
            f"A variável de ambiente obrigatória {name} não foi definida."
        )
    return value


DEBUG = False
SECRET_KEY = required_env("DJANGO_SECRET_KEY")

ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS")
if not ALLOWED_HOSTS:
    raise ImproperlyConfigured("Defina DJANGO_ALLOWED_HOSTS em produção.")
if "*" in ALLOWED_HOSTS or any("://" in host for host in ALLOWED_HOSTS):
    raise ImproperlyConfigured(
        "DJANGO_ALLOWED_HOSTS deve conter somente nomes de host, sem esquema."
    )

CSRF_TRUSTED_ORIGINS = env_list("DJANGO_CSRF_TRUSTED_ORIGINS")
for origin in CSRF_TRUSTED_ORIGINS:
    parsed_origin = urlparse(origin)
    if parsed_origin.scheme != "https" or not parsed_origin.netloc:
        raise ImproperlyConfigured(
            "DJANGO_CSRF_TRUSTED_ORIGINS deve conter origens HTTPS completas."
        )

database_url = required_env("DATABASE_URL")
database_sslmode = parse_qs(urlparse(database_url).query).get("sslmode", [""])[-1]
if database_sslmode not in {"require", "verify-ca", "verify-full"}:
    raise ImproperlyConfigured(
        "DATABASE_URL deve exigir TLS com sslmode=require, verify-ca ou verify-full."
    )

DATABASES = {
    "default": dj_database_url.parse(
        database_url,
        conn_max_age=600,
        conn_health_checks=True,
    )
}

# A API HTTPS do Resend preserva a interface de e-mail do Django e exige
# apenas permissao de envio.
EMAIL_BACKEND = "anymail.backends.resend.EmailBackend"
ANYMAIL = {"RESEND_API_KEY": required_env("RESEND_API_KEY")}
DEFAULT_FROM_EMAIL = required_env("DEFAULT_FROM_EMAIL")
SERVER_EMAIL = DEFAULT_FROM_EMAIL

# WhiteNoise serve apenas arquivos estáticos coletados; uploads continuam fora
# desse fluxo e não devem depender do filesystem local da aplicação.
MIDDLEWARE.insert(1, "whitenoise.middleware.WhiteNoiseMiddleware")  # noqa: F405
STORAGES = {
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
    }
}

SECURE_SSL_REDIRECT = env_bool("DJANGO_SECURE_SSL_REDIRECT", True)
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True

# Só confie nesse cabeçalho quando o proxy à frente da aplicação for controlado
# e o tiver normalizado.
if env_bool("DJANGO_TRUST_X_FORWARDED_PROTO", False):
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

# Um ano, subdomínios e preload atendem ao checklist de deploy do Django. Só
# desabilite os dois últimos se houver algum subdomínio sem HTTPS controlado.
SECURE_HSTS_SECONDS = env_int("DJANGO_HSTS_SECONDS", 31_536_000)
SECURE_HSTS_INCLUDE_SUBDOMAINS = env_bool("DJANGO_HSTS_INCLUDE_SUBDOMAINS", True)
SECURE_HSTS_PRELOAD = env_bool("DJANGO_HSTS_PRELOAD", True)
