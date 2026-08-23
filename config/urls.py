"""Rotas raiz do BidXchange."""

from django.conf import settings
from django.contrib import admin
from django.urls import include, path

from apps.core import views as core_views

handler404 = "apps.core.views.page_not_found"
handler403 = "apps.core.views.permission_denied"
handler500 = "apps.core.views.server_error"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("conta/", include("apps.accounts.urls")),
    path("painel/", include("apps.core.dashboard_urls")),
    path("cotacoes/", include("apps.quotes.urls")),
    path("propostas/", include("apps.proposals.urls")),
    path("mensagens/", include("apps.chat.urls")),
    path("", include("apps.core.urls")),
]

if settings.DEBUG:
    urlpatterns.extend(
        [
            path(
                "__preview__/404/",
                core_views.page_not_found,
                {"exception": None},
                name="404-preview",
            ),
            path(
                "__preview__/403/",
                core_views.permission_denied,
                {"exception": None},
                name="403-preview",
            ),
            path(
                "__preview__/500/",
                core_views.server_error,
                name="500-preview",
            ),
        ]
    )
