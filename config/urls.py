"""Rotas raiz do BidXchange."""

from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("conta/", include("apps.accounts.urls")),
    path("painel/", include("apps.dashboard.urls")),
    path("cotacoes/", include("apps.quotes.urls")),
    path("propostas/", include("apps.proposals.urls")),
    path("mensagens/", include("apps.chat.urls")),
    path("", include("apps.core.urls")),
]
