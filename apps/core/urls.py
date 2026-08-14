"""Rotas publicas e transversais do BidXchange."""

from django.urls import path

from . import views

app_name = "core"

urlpatterns = [
    path("__design__/", views.design_lab_preview, name="design-lab-index"),
    path(
        "__design__/<slug:preview_name>/",
        views.design_lab_preview,
        name="design-lab-preview",
    ),
    path("", views.HomeView.as_view(), name="home"),
    path("health/", views.health_check, name="health-check"),
    path("status/", views.SystemStatusView.as_view(), name="system-status"),
    path("favoritos/", views.FavoritesView.as_view(), name="favorites"),
    path(
        "favoritos/<uuid:supplier_id>/alternar/",
        views.FavoriteToggleView.as_view(),
        name="favorite-toggle",
    ),
    path("avaliacoes/", views.RatingsView.as_view(), name="ratings"),
    path(
        "avaliacoes/<uuid:quote_id>/",
        views.RatingCreateView.as_view(),
        name="rating-create",
    ),
    path("notificacoes/", views.NotificationsView.as_view(), name="notifications"),
    path(
        "notificacoes/marcar-lidas/",
        views.NotificationMarkAllReadView.as_view(),
        name="notifications-read-all",
    ),
    path("votacoes/", views.VotesView.as_view(), name="votes"),
    path(
        "votacoes/nova/<uuid:quote_id>/",
        views.PollCreateView.as_view(),
        name="poll-create",
    ),
    path(
        "votacoes/<uuid:poll_id>/",
        views.PollDetailView.as_view(),
        name="poll-detail",
    ),
    path("suporte/", views.PublicSupportView.as_view(), name="support"),
    path("suporte/chamados/", views.SupportView.as_view(), name="support-requests"),
    path("relatorios/", views.ReportsView.as_view(), name="reports"),
]
