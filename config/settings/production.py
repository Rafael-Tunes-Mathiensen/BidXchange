"""Configurações de produção seguras para a implantação no Render."""

import os
from urllib.parse import urlparse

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

# Render expõe o hostname público do serviço no ambiente. Isso permite o
# primeiro deploy sem conhecer antecipadamente o subdomínio .onrender.com.
render_external_hostname = os.getenv("RENDER_EXTERNAL_HOSTNAME", "").strip()
ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS")
if render_external_hostname and render_external_hostname not in ALLOWED_HOSTS:
    ALLOWED_HOSTS.append(render_external_hostname)

if not ALLOWED_HOSTS:
    raise ImproperlyConfigured(
        "Defina DJANGO_ALLOWED_HOSTS ou execute a aplicação em um serviço Render."
    )
if "*" in ALLOWED_HOSTS or any("://" in host for host in ALLOWED_HOSTS):
    raise ImproperlyConfigured(
        "DJANGO_ALLOWED_HOSTS deve conter somente nomes de host, sem esquema."
    )

CSRF_TRUSTED_ORIGINS = env_list("DJANGO_CSRF_TRUSTED_ORIGINS")
render_external_origin = f"https://{render_external_hostname}"
if render_external_hostname and render_external_origin not in CSRF_TRUSTED_ORIGINS:
    CSRF_TRUSTED_ORIGINS.append(render_external_origin)

for origin in CSRF_TRUSTED_ORIGINS:
    parsed_origin = urlparse(origin)
    if parsed_origin.scheme != "https" or not parsed_origin.netloc:
        raise ImproperlyConfigured(
            "DJANGO_CSRF_TRUSTED_ORIGINS deve conter origens HTTPS completas."
        )

DATABASES = {
    "default": dj_database_url.parse(
        required_env("DATABASE_URL"),
        conn_max_age=600,
        conn_health_checks=True,
    )
}

# O Render gratuito bloqueia as portas SMTP usuais. A API HTTPS do Resend
# preserva a interface de e-mail do Django e exige apenas permissao de envio.
EMAIL_BACKEND = "anymail.backends.resend.EmailBackend"
ANYMAIL = {"RESEND_API_KEY": required_env("RESEND_API_KEY")}
DEFAULT_FROM_EMAIL = required_env("DEFAULT_FROM_EMAIL")
SERVER_EMAIL = DEFAULT_FROM_EMAIL

# WhiteNoise serve apenas arquivos estáticos coletados; uploads continuam fora
# desse fluxo e não devem depender do filesystem efêmero do Render.
MIDDLEWARE.insert(1, "whitenoise.middleware.WhiteNoiseMiddleware")  # noqa: F405
STORAGES = {
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
    }
}

SECURE_SSL_REDIRECT = env_bool("DJANGO_SECURE_SSL_REDIRECT", True)
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True

# Render encerra TLS no proxy. Fora do Render, só confie nesse cabeçalho quando
# o proxy à frente da aplicação for controlado e o tiver normalizado.
if env_bool("DJANGO_TRUST_X_FORWARDED_PROTO", "RENDER" in os.environ):
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

# Um ano, subdomínios e preload atendem ao checklist de deploy do Django. Só
# desabilite os dois últimos se houver algum subdomínio sem HTTPS controlado.
SECURE_HSTS_SECONDS = env_int("DJANGO_HSTS_SECONDS", 31_536_000)
SECURE_HSTS_INCLUDE_SUBDOMAINS = env_bool("DJANGO_HSTS_INCLUDE_SUBDOMAINS", True)
SECURE_HSTS_PRELOAD = env_bool("DJANGO_HSTS_PRELOAD", True)
