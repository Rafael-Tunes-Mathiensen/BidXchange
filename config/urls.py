"""Rotas raiz do BidXchange."""

from django.conf import settings
from django.contrib import admin
from django.urls import include, path

from accounts import public_views

handler404 = "accounts.public_views.page_not_found"
handler403 = "accounts.public_views.permission_denied"
handler500 = "accounts.public_views.server_error"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("conta/", include("accounts.urls")),
    path("conta/", include("bidxchange.account_urls")),
    path("painel/", include("bidxchange.dashboard_urls")),
    path("cotacoes/", include("bidxchange.quote_urls")),
    path("propostas/", include("bidxchange.proposal_urls")),
    path("mensagens/", include("bidxchange.chat_urls")),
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
                "__preview__/500/",
                public_views.server_error,
                name="500-preview",
            ),
        ]
    )
