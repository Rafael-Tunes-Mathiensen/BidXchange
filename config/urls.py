"""Rotas raiz do BidXchange."""

from django.conf import settings
from django.contrib import admin
from django.urls import include, path

from apps.core import views as core_views

handler404 = "apps.core.views.page_not_found"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("conta/", include("apps.accounts.urls")),
    path("painel/", include("apps.dashboard.urls")),
    path("cotacoes/", include("apps.quotes.urls")),
    path("propostas/", include("apps.proposals.urls")),
    path("mensagens/", include("apps.chat.urls")),
    path("", include("apps.core.urls")),
]

if settings.DEBUG:
    urlpatterns.append(
        path(
            "__preview__/404/",
            core_views.page_not_found,
            {"exception": None},
            name="404-preview",
        )
    )
