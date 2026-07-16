"""Rotas da aplicação core."""

from django.urls import path

from . import views

app_name = "core"

urlpatterns = [
    path("", views.HomeView.as_view(), name="home"),
    path("health/", views.health_check, name="health-check"),
    path("favoritos/", views.FavoritesView.as_view(), name="favorites"),
    path("avaliacoes/", views.RatingsView.as_view(), name="ratings"),
    path("notificacoes/", views.NotificationsView.as_view(), name="notifications"),
    path("votacoes/", views.VotesView.as_view(), name="votes"),
    path("suporte/", views.SupportView.as_view(), name="support"),
    path("relatorios/", views.ReportsView.as_view(), name="reports"),
]
