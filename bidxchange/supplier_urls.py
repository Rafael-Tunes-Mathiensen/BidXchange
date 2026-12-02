"""URLs exclusivas dos fornecedores."""

from django.contrib.auth import views as auth_views
from django.urls import path, reverse_lazy

from accounts.models import Organization
from bidxchange.routing import organization_workspace_required, workspace_routes
from bidxchange.views.account import OrganizationSwitchView
from bidxchange.views.chat import InboxView, ThreadView
from bidxchange.views.core import (
    DashboardView,
    NotificationMarkAllReadView,
    NotificationOpenView,
    NotificationsView,
    SupportView,
)
from bidxchange.views.profile import ProfileView
from bidxchange.views.proposal_review import ReceivedReviewsView
from bidxchange.views.proposals import (
    ProposalDetailView,
    ProposalListView,
    ProposalSubmitView,
)
from bidxchange.views.quotes import QuoteDetailView, QuoteHistoryView, QuoteListView
from bidxchange.views.team import TeamView

app_name = "supplier"
supplier_only = organization_workspace_required(Organization.Kind.SUPPLIER)
password_context = {
    "workspace_base_template": "bidxchange/supplier/base.html",
    "workspace_routes": workspace_routes("supplier"),
}


def protected(view):
    return supplier_only(view)


urlpatterns = [
    path(
        "",
        protected(
            DashboardView.as_view(template_name="bidxchange/supplier/dashboard.html")
        ),
        name="dashboard",
    ),
    path(
        "oportunidades/",
        protected(
            QuoteListView.as_view(template_name="bidxchange/supplier/quotes/list.html")
        ),
        name="quote-list",
    ),
    path(
        "oportunidades/<uuid:quote_id>/",
        protected(
            QuoteDetailView.as_view(
                template_name="bidxchange/supplier/quotes/detail.html"
            )
        ),
        name="quote-detail",
    ),
    path(
        "oportunidades/<uuid:quote_id>/historico/",
        protected(QuoteHistoryView.as_view()),
        name="quote-history",
    ),
    path(
        "propostas/",
        protected(
            ProposalListView.as_view(
                template_name="bidxchange/supplier/proposals/list.html"
            )
        ),
        name="proposal-list",
    ),
    path(
        "propostas/enviar/<uuid:quote_id>/",
        protected(ProposalSubmitView.as_view()),
        name="proposal-submit",
    ),
    path(
        "propostas/<uuid:proposal_id>/",
        protected(
            ProposalDetailView.as_view(
                template_name="bidxchange/supplier/proposals/detail.html"
            )
        ),
        name="proposal-detail",
    ),
    path(
        "mensagens/",
        protected(
            InboxView.as_view(template_name="bidxchange/supplier/chat/inbox.html")
        ),
        name="chat-inbox",
    ),
    path(
        "mensagens/<uuid:conversation_id>/",
        protected(
            ThreadView.as_view(template_name="bidxchange/supplier/chat/inbox.html")
        ),
        name="chat-thread",
    ),
    path(
        "notificacoes/",
        protected(
            NotificationsView.as_view(
                template_name="bidxchange/supplier/core/notifications.html"
            )
        ),
        name="notifications",
    ),
    path(
        "notificacoes/<uuid:notification_id>/abrir/",
        protected(NotificationOpenView.as_view()),
        name="notification-open",
    ),
    path(
        "notificacoes/marcar-lidas/",
        protected(NotificationMarkAllReadView.as_view()),
        name="notifications-read-all",
    ),
    path(
        "avaliacoes/",
        protected(ReceivedReviewsView.as_view()),
        name="ratings",
    ),
    path(
        "suporte/",
        protected(
            SupportView.as_view(template_name="bidxchange/supplier/core/support.html")
        ),
        name="support",
    ),
    path(
        "conta/perfil/",
        protected(
            ProfileView.as_view(
                template_name="bidxchange/supplier/account/profile.html"
            )
        ),
        name="profile",
    ),
    path(
        "conta/equipe/",
        protected(
            TeamView.as_view(template_name="bidxchange/supplier/account/team.html")
        ),
        name="team",
    ),
    path(
        "conta/organizacao/alternar/",
        protected(OrganizationSwitchView.as_view()),
        name="organization-switch",
    ),
    path(
        "conta/seguranca/senha/",
        protected(
            auth_views.PasswordChangeView.as_view(
                template_name="bidxchange/supplier/account/password_change_form.html",
                success_url=reverse_lazy("supplier:password-change-done"),
                extra_context=password_context,
            )
        ),
        name="password-change",
    ),
    path(
        "conta/seguranca/senha/alterada/",
        protected(
            auth_views.PasswordChangeDoneView.as_view(
                template_name="bidxchange/supplier/account/password_change_done.html",
                extra_context=password_context,
            )
        ),
        name="password-change-done",
    ),
]
