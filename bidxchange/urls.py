"""Rotas públicas e transversais do BidXchange."""

from django.urls import path
from django.views.generic import RedirectView

from accounts import public_views

from .views.core import SupportAttachmentDownloadView
from .views.system_admin import (
    AccountManagementView,
    DirectoryOrganizationView,
    DirectoryUserView,
    DirectoryView,
    ReportDetailView,
    ReportExportView,
    ReportHistoryView,
    ReportsView,
    SupportAdminView,
)
from .views.workspace import (
    WorkspaceEntryView,
    WorkspaceSectionEntryView,
    WorkspaceUnavailableView,
)

app_name = "core"

urlpatterns = [
    path("", public_views.HomeView.as_view(), name="home"),
    path("acessar/", WorkspaceEntryView.as_view(), name="workspace-entry"),
    path(
        "acessar/sem-organizacao/",
        WorkspaceUnavailableView.as_view(),
        name="workspace-unavailable",
    ),
    path(
        "acessar/cotacoes/",
        WorkspaceSectionEntryView.as_view(route_name="quote-list"),
        name="workspace-quotes",
    ),
    path(
        "acessar/notificacoes/",
        WorkspaceSectionEntryView.as_view(route_name="notifications"),
        name="workspace-notifications",
    ),
    path(
        "acessar/suporte/",
        WorkspaceSectionEntryView.as_view(route_name="support"),
        name="workspace-support",
    ),
    path("painel/", WorkspaceEntryView.as_view(), name="legacy-dashboard"),
    path(
        "cotacoes/",
        WorkspaceSectionEntryView.as_view(route_name="quote-list"),
        name="legacy-quotes",
    ),
    path(
        "propostas/",
        WorkspaceSectionEntryView.as_view(route_name="proposal-list"),
        name="legacy-proposals",
    ),
    path(
        "mensagens/",
        WorkspaceSectionEntryView.as_view(route_name="chat-inbox"),
        name="legacy-chat",
    ),
    path(
        "administracao/",
        RedirectView.as_view(pattern_name="core:admin-support"),
        name="admin-home",
    ),
    path(
        "chamados/<uuid:pk>/anexo/",
        SupportAttachmentDownloadView.as_view(),
        name="support-attachment",
    ),
    path(
        "administracao/chamados/",
        SupportAdminView.as_view(),
        name="admin-support",
    ),
    path(
        "administracao/relatorios/",
        ReportsView.as_view(),
        name="admin-reports",
    ),
    path(
        "administracao/relatorios/historico/",
        ReportHistoryView.as_view(),
        name="admin-report-history",
    ),
    path(
        "administracao/relatorios/historico/<uuid:report_id>/",
        ReportDetailView.as_view(),
        name="admin-report-detail",
    ),
    path(
        "administracao/relatorios/historico/<uuid:report_id>/exportar/",
        ReportExportView.as_view(),
        name="admin-report-export",
    ),
    path(
        "administracao/consulta/",
        DirectoryView.as_view(),
        name="admin-directory",
    ),
    path(
        "administracao/consulta/usuarios/<uuid:pk>/",
        DirectoryUserView.as_view(),
        name="admin-directory-user",
    ),
    path(
        "administracao/consulta/organizacoes/<uuid:pk>/",
        DirectoryOrganizationView.as_view(),
        name="admin-directory-organization",
    ),
    path(
        "administracao/contas/",
        AccountManagementView.as_view(),
        name="admin-accounts",
    ),
    path("health/", public_views.health_check, name="health-check"),
    path("termos/", public_views.TermsView.as_view(), name="terms"),
    path("privacidade/", public_views.PrivacyView.as_view(), name="privacy"),
    path("suporte/", public_views.PublicSupportView.as_view(), name="support"),
]
