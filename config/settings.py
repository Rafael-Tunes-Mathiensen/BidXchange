"""Configurações compartilhadas por todos os ambientes."""

from __future__ import annotations

import os
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import dj_database_url
from django.core.exceptions import ImproperlyConfigured
from django.utils.csp import CSP
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

VALID_ENVIRONMENTS = frozenset({"development", "preview", "production"})
VERCEL_ENVIRONMENT = os.getenv("VERCEL_ENV", "").strip().lower()
VERCEL_URL = os.getenv("VERCEL_URL", "").strip().lower()
VERCEL_BRANCH_URL = os.getenv("VERCEL_BRANCH_URL", "").strip().lower()
IS_VERCEL = os.getenv("VERCEL", "").strip() == "1"

ENVIRONMENT = os.getenv("DJANGO_ENV", "").strip().lower()
if not ENVIRONMENT:
    if IS_VERCEL:
        raise ImproperlyConfigured(
            "DJANGO_ENV deve ser definida explicitamente nos deployments da Vercel."
        )
    ENVIRONMENT = "development"

if ENVIRONMENT not in VALID_ENVIRONMENTS:
    accepted_environments = ", ".join(sorted(VALID_ENVIRONMENTS))
    raise ImproperlyConfigured(
        "DJANGO_ENV possui um valor inválido. "
        f"Use um destes ambientes: {accepted_environments}."
    )

if IS_VERCEL and VERCEL_ENVIRONMENT != ENVIRONMENT:
    raise ImproperlyConfigured(
        "DJANGO_ENV deve corresponder à variável VERCEL_ENV definida pela Vercel."
    )

IS_DEPLOYMENT = ENVIRONMENT in {"preview", "production"}


def env_bool(name: str, default: bool = False) -> bool:
    """Converta uma variável de ambiente em booleano estrito."""
    value = os.getenv(name)
    if value is None:
        return default

    normalized = value.strip().lower()
    if normalized in {"1", "true", "yes", "on"}:
        return True
    if normalized in {"0", "false", "no", "off"}:
        return False
    raise ValueError(f"{name} deve ser um valor booleano válido.")


def env_list(name: str, default: tuple[str, ...] = ()) -> list[str]:
    """Leia uma lista separada por vírgulas, ignorando itens vazios."""
    value = os.getenv(name)
    if value is None:
        return list(default)
    return [item.strip() for item in value.split(",") if item.strip()]


def env_int(name: str, default: int) -> int:
    """Leia um inteiro não negativo de uma variável de ambiente."""
    value = os.getenv(name)
    if value is None:
        return default

    try:
        parsed_value = int(value)
    except ValueError as exc:
        raise ValueError(f"{name} deve ser um número inteiro válido.") from exc

    if parsed_value < 0:
        raise ValueError(f"{name} não pode ser negativo.")
    return parsed_value


def required_env(name: str) -> str:
    """Exija valores que não podem ter fallback em produção."""
    value = os.getenv(name, "").strip()
    if not value:
        raise ImproperlyConfigured(
            f"A variável de ambiente obrigatória {name} não foi definida."
        )
    return value


SECRET_KEY = (
    required_env("DJANGO_SECRET_KEY")
    if IS_DEPLOYMENT
    else os.getenv(
        "DJANGO_SECRET_KEY",
        "django-insecure-local-development-only-never-use-in-production",
    )
)

DEBUG = not IS_DEPLOYMENT
ALLOWED_HOSTS = (
    env_list("DJANGO_ALLOWED_HOSTS")
    if IS_DEPLOYMENT
    else ["localhost", "127.0.0.1", "[::1]"]
)
if ENVIRONMENT == "preview":
    for vercel_host in (VERCEL_URL, VERCEL_BRANCH_URL):
        if vercel_host and vercel_host not in ALLOWED_HOSTS:
            ALLOWED_HOSTS.append(vercel_host)
if IS_DEPLOYMENT and (
    not ALLOWED_HOSTS
    or "*" in ALLOWED_HOSTS
    or any("://" in host for host in ALLOWED_HOSTS)
):
    raise ImproperlyConfigured(
        "DJANGO_ALLOWED_HOSTS deve conter nomes de host explícitos, sem esquema."
    )

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "accounts.apps.AccountsConfig",
    "bidxchange.apps.BidXchangeConfig",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "django.middleware.csp.ContentSecurityPolicyMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "django.template.context_processors.csp",
                "config.context_processors.feature_flags",
            ],
        },
    }
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

ENABLE_REALTIME = env_bool("ENABLE_REALTIME", not IS_DEPLOYMENT)
REDIS_URL = os.getenv("REDIS_URL", "").strip()
CHANNEL_LAYERS = {
    "default": (
        {
            "BACKEND": "channels_redis.core.RedisChannelLayer",
            "CONFIG": {"hosts": [REDIS_URL]},
        }
        if ENABLE_REALTIME and REDIS_URL
        else {"BACKEND": "channels.layers.InMemoryChannelLayer"}
    )
}

DATABASE_URL = (
    required_env("DATABASE_URL")
    if IS_DEPLOYMENT
    else os.getenv(
        "DATABASE_URL",
        "postgresql://bidxchange:bidxchange-local@127.0.0.1:5432/bidxchange",
    )
)
if IS_DEPLOYMENT:
    database_sslmode = parse_qs(urlparse(DATABASE_URL).query).get("sslmode", [""])[-1]
    if database_sslmode not in {"require", "verify-ca", "verify-full"}:
        raise ImproperlyConfigured(
            "DATABASE_URL deve exigir TLS com sslmode=require, "
            "verify-ca ou verify-full."
        )
DATABASES = {
    "default": dj_database_url.parse(
        DATABASE_URL,
        conn_max_age=0,
    )
}
if IS_DEPLOYMENT:
    # O endpoint de runtime usa pooling transacional; cursores nomeados não
    # podem sobreviver à troca de conexão entre transações.
    DATABASES["default"]["DISABLE_SERVER_SIDE_CURSORS"] = True
    migration_database_url = os.getenv("DATABASE_MIGRATION_URL", "").strip()
    if migration_database_url:
        migration_sslmode = parse_qs(urlparse(migration_database_url).query).get(
            "sslmode", [""]
        )[-1]
        if migration_sslmode not in {"require", "verify-ca", "verify-full"}:
            raise ImproperlyConfigured(
                "DATABASE_MIGRATION_URL deve exigir TLS com sslmode=require, "
                "verify-ca ou verify-full."
            )
        DATABASES["migration"] = dj_database_url.parse(
            migration_database_url,
            conn_max_age=0,
        )
else:
    DATABASES["migration"] = {
        **DATABASES["default"],
        "TEST": {"MIRROR": "default"},
    }

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": (
            "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"
        ),
        "OPTIONS": {"user_attributes": ("full_name", "email")},
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 12},
    },
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

AUTH_USER_MODEL = "accounts.User"
LOGIN_URL = "accounts:login"
LOGIN_REDIRECT_URL = "core:workspace-entry"
LOGOUT_REDIRECT_URL = "core:home"

# Os links transacionais são curtos, de uso único e configuráveis por ambiente.
DEFAULT_FROM_EMAIL = os.getenv(
    "DEFAULT_FROM_EMAIL", "BidXchange <nao-responda@bidxchange.local>"
)
# O SMTP nunca pode prender a requisição ou o worker; a fila reenvia as falhas.
EMAIL_TIMEOUT = env_int("EMAIL_TIMEOUT", 10)
EMAIL_OUTBOX_MAX_ATTEMPTS = env_int("EMAIL_OUTBOX_MAX_ATTEMPTS", 6)
EMAIL_OUTBOX_LEASE_SECONDS = env_int("EMAIL_OUTBOX_LEASE_SECONDS", 120)
PASSWORD_RESET_TIMEOUT = env_int("PASSWORD_RESET_TIMEOUT", 3_600)
PASSWORD_RESET_RATE_LIMIT = env_int("PASSWORD_RESET_RATE_LIMIT", 5)
PASSWORD_RESET_RATE_WINDOW = env_int("PASSWORD_RESET_RATE_WINDOW", 300)
LOGIN_RATE_LIMIT = env_int("LOGIN_RATE_LIMIT", 5)
LOGIN_RATE_WINDOW = env_int("LOGIN_RATE_WINDOW", 300)
EMAIL_VERIFICATION_TIMEOUT = env_int("EMAIL_VERIFICATION_TIMEOUT", 86_400)
EMAIL_VERIFICATION_RESEND_COOLDOWN = env_int("EMAIL_VERIFICATION_RESEND_COOLDOWN", 60)
TEAM_INVITATION_TIMEOUT = env_int("TEAM_INVITATION_TIMEOUT", 604_800)
SUPPLIER_INVITATION_TIMEOUT = env_int(
    "SUPPLIER_INVITATION_TIMEOUT", TEAM_INVITATION_TIMEOUT
)
SUPPLIER_INVITATION_RATE_LIMIT = env_int("SUPPLIER_INVITATION_RATE_LIMIT", 20)
SUPPLIER_INVITATION_RATE_WINDOW = env_int("SUPPLIER_INVITATION_RATE_WINDOW", 3_600)

LANGUAGE_CODE = "pt-br"
TIME_ZONE = "America/Sao_Paulo"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"

MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Limites da aplicação complementam os limites que devem existir no proxy.
DATA_UPLOAD_MAX_MEMORY_SIZE = 2_621_440
FILE_UPLOAD_MAX_MEMORY_SIZE = 2_621_440
DATA_UPLOAD_MAX_NUMBER_FIELDS = 1_000
FILE_UPLOAD_PERMISSIONS = 0o640

SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_HTTPONLY = True
CSRF_FAILURE_VIEW = "accounts.public_views.csrf_failure"
X_FRAME_OPTIONS = "DENY"
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
SECURE_CROSS_ORIGIN_OPENER_POLICY = "same-origin"

# Bootstrap e os demais recursos de interface são servidos pela própria origem.
SECURE_CSP = {
    "default-src": [CSP.SELF],
    "base-uri": [CSP.SELF],
    "connect-src": [CSP.SELF],
    "font-src": [CSP.SELF],
    "form-action": [CSP.SELF],
    "frame-ancestors": [CSP.NONE],
    "img-src": [CSP.SELF, "data:"],
    "object-src": [CSP.NONE],
    "script-src": [CSP.SELF],
    "style-src": [CSP.SELF],
}

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "standard": {
            "format": "{levelname} {asctime} {name} {message}",
            "style": "{",
        }
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "standard",
        }
    },
    "root": {"handlers": ["console"], "level": "INFO"},
    "loggers": {
        "django.security": {
            "handlers": ["console"],
            "level": "WARNING",
            "propagate": False,
        }
    },
}

if IS_DEPLOYMENT:
    CSRF_TRUSTED_ORIGINS = env_list("DJANGO_CSRF_TRUSTED_ORIGINS")
    if ENVIRONMENT == "preview":
        for vercel_host in (VERCEL_URL, VERCEL_BRANCH_URL):
            vercel_origin = f"https://{vercel_host}" if vercel_host else ""
            if vercel_origin and vercel_origin not in CSRF_TRUSTED_ORIGINS:
                CSRF_TRUSTED_ORIGINS.append(vercel_origin)
    for origin in CSRF_TRUSTED_ORIGINS:
        parsed_origin = urlparse(origin)
        if parsed_origin.scheme != "https" or not parsed_origin.netloc:
            raise ImproperlyConfigured(
                "DJANGO_CSRF_TRUSTED_ORIGINS deve conter origens HTTPS completas."
            )

    # O Gmail exige uma senha de app, nunca a senha normal da conta.
    EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
    EMAIL_HOST = "smtp.gmail.com"
    EMAIL_PORT = 587
    EMAIL_USE_TLS = True
    EMAIL_HOST_USER = required_env("EMAIL_HOST_USER")
    EMAIL_HOST_PASSWORD = required_env("EMAIL_HOST_PASSWORD")
    DEFAULT_FROM_EMAIL = os.getenv(
        "DEFAULT_FROM_EMAIL", "BidXchange <app.bidxchange@gmail.com>"
    )
    SERVER_EMAIL = DEFAULT_FROM_EMAIL

    MIDDLEWARE.insert(1, "whitenoise.middleware.WhiteNoiseMiddleware")
    STORAGES = {
        "staticfiles": {
            "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
        }
    }

    SECURE_SSL_REDIRECT = env_bool("DJANGO_SECURE_SSL_REDIRECT", True)
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    if env_bool("DJANGO_TRUST_X_FORWARDED_PROTO", False):
        SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_HSTS_SECONDS = env_int("DJANGO_HSTS_SECONDS", 31_536_000)
    SECURE_HSTS_INCLUDE_SUBDOMAINS = env_bool("DJANGO_HSTS_INCLUDE_SUBDOMAINS", True)
    SECURE_HSTS_PRELOAD = env_bool("DJANGO_HSTS_PRELOAD", True)
else:
    EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"

# Dias após o prazo da cotação para a instituição decidir antes do encerramento.
QUOTE_DECISION_WINDOW_DAYS = env_int("QUOTE_DECISION_WINDOW_DAYS", 30)
