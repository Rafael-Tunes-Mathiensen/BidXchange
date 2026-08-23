"""Rotas publicas e transversais do BidXchange."""

from django.urls import path

from apps.proposals.review_views import RatingCreateView, RatingsView
from apps.quotes.engagement_views import (
    FavoritesView,
    FavoriteToggleView,
    PollCreateView,
    PollDetailView,
    VotesView,
)

from . import views

app_name = "core"

urlpatterns = [
    path("", views.HomeView.as_view(), name="home"),
    path("health/", views.health_check, name="health-check"),
    path("status/", views.SystemStatusView.as_view(), name="system-status"),
    path("termos/", views.TermsView.as_view(), name="terms"),
    path("privacidade/", views.PrivacyView.as_view(), name="privacy"),
    path("favoritos/", FavoritesView.as_view(), name="favorites"),
    path(
        "favoritos/<uuid:supplier_id>/alternar/",
        FavoriteToggleView.as_view(),
        name="favorite-toggle",
    ),
    path("avaliacoes/", RatingsView.as_view(), name="ratings"),
    path(
        "avaliacoes/<uuid:quote_id>/",
        RatingCreateView.as_view(),
        name="rating-create",
    ),
    path("notificacoes/", views.NotificationsView.as_view(), name="notifications"),
    path(
        "notificacoes/<uuid:notification_id>/abrir/",
        views.NotificationOpenView.as_view(),
        name="notification-open",
    ),
    path(
        "notificacoes/marcar-lidas/",
        views.NotificationMarkAllReadView.as_view(),
        name="notifications-read-all",
    ),
    path("votacoes/", VotesView.as_view(), name="votes"),
    path(
        "votacoes/nova/<uuid:quote_id>/",
        PollCreateView.as_view(),
        name="poll-create",
    ),
    path(
        "votacoes/<uuid:poll_id>/",
        PollDetailView.as_view(),
        name="poll-detail",
    ),
    path("suporte/", views.PublicSupportView.as_view(), name="support"),
    path("suporte/chamados/", views.SupportView.as_view(), name="support-requests"),
    path("relatorios/", views.ReportsView.as_view(), name="reports"),
]
