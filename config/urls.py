"""Rotas raiz do BidXchange."""

from django.conf import settings
from django.urls import include, path
from django.views.generic import RedirectView

from accounts import public_views
from accounts.cron_views import (
    close_expired_quotes_cron,
    delete_expired_pending_accounts_cron,
    send_pending_emails_cron,
)

handler404 = "accounts.public_views.page_not_found"
handler403 = "accounts.public_views.permission_denied"
handler500 = "accounts.public_views.server_error"

urlpatterns = [
    path(
        "api/cron/delete-expired-pending-accounts/",
        delete_expired_pending_accounts_cron,
        name="delete-expired-pending-accounts-cron",
    ),
    path(
        "api/cron/send-pending-emails/",
        send_pending_emails_cron,
        name="send-pending-emails-cron",
    ),
    path(
        "api/cron/close-expired-quotes/",
        close_expired_quotes_cron,
        name="close-expired-quotes-cron",
    ),
    path(
        "login/",
        RedirectView.as_view(pattern_name="accounts:login", permanent=False),
        name="login-alias",
    ),
    path(
        "cadastro/",
        RedirectView.as_view(pattern_name="accounts:signup", permanent=False),
        name="signup-alias",
    ),
    path(
        "conta/",
        RedirectView.as_view(pattern_name="accounts:login", permanent=False),
        name="account-entry",
    ),
    path("conta/", include("accounts.urls")),
    path("instituicao/", include("bidxchange.institution_urls")),
    path("fornecedor/", include("bidxchange.supplier_urls")),
    path("", include("bidxchange.urls")),
]

if settings.DEBUG:
    urlpatterns.extend(
        [
            path(
                "__preview__/404/",
                public_views.page_not_found,
                {"exception": None},
                name="404-preview",
            ),
            path(
                "__preview__/403/",
                public_views.permission_denied,
                {"exception": None},
                name="403-preview",
            ),
            path(
                "__preview__/csrf/",
                public_views.csrf_failure,
                name="csrf-preview",
            ),
            path(
                "__preview__/500/",
                public_views.server_error,
                name="500-preview",
            ),
        ]
    )
