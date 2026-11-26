"""URLs exclusivas das instituições de ensino."""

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
from bidxchange.views.proposal_review import RatingCreateView, RatingsView
from bidxchange.views.proposals import (
    ProposalCompareView,
    ProposalCriteriaView,
    ProposalDetailView,
    ProposalListView,
    ProposalSelectView,
)
from bidxchange.views.quote_engagement import (
    FavoriteRemoveView,
    FavoritesView,
    FavoriteToggleView,
    PollCreateView,
    PollDetailView,
    VotesView,
)
from bidxchange.views.quotes import (
    QuoteCloseView,
    QuoteCreateView,
    QuoteDeadlineExtensionView,
    QuoteDetailView,
    QuoteListView,
    QuoteUpdateView,
)
from bidxchange.views.team import TeamView

app_name = "institution"
institution_only = organization_workspace_required(Organization.Kind.INSTITUTION)
password_context = {
    "workspace_base_template": "bidxchange/institution/base.html",
    "workspace_routes": workspace_routes("institution"),
}


def protected(view):
    return institution_only(view)


urlpatterns = [
    path(
        "",
        protected(
            DashboardView.as_view(template_name="bidxchange/institution/dashboard.html")
        ),
        name="dashboard",
    ),
    path(
        "cotacoes/",
        protected(
            QuoteListView.as_view(
                template_name="bidxchange/institution/quotes/list.html"
            )
        ),
        name="quote-list",
    ),
    path(
        "cotacoes/nova/",
        protected(
            QuoteCreateView.as_view(
                template_name="bidxchange/institution/quotes/create.html"
            )
        ),
        name="quote-create",
    ),
    path(
        "cotacoes/<uuid:quote_id>/",
        protected(
            QuoteDetailView.as_view(
                template_name="bidxchange/institution/quotes/detail.html"
            )
        ),
        name="quote-detail",
    ),
    path(
        "cotacoes/<uuid:quote_id>/editar/",
        protected(
            QuoteUpdateView.as_view(
                template_name="bidxchange/institution/quotes/form.html"
            )
        ),
        name="quote-update",
    ),
    path(
        "cotacoes/<uuid:quote_id>/prorrogar/",
        protected(QuoteDeadlineExtensionView.as_view()),
        name="quote-extend-deadline",
    ),
    path(
        "cotacoes/<uuid:quote_id>/encerrar/",
        protected(QuoteCloseView.as_view()),
        name="quote-close",
    ),
    path(
        "propostas/",
        protected(
            ProposalListView.as_view(
                template_name="bidxchange/institution/proposals/list.html"
            )
        ),
        name="proposal-list",
    ),
    path(
        "propostas/comparar/<uuid:quote_id>/",
        protected(
            ProposalCompareView.as_view(
                template_name="bidxchange/institution/proposals/compare.html"
            )
        ),
        name="proposal-compare",
    ),
    path(
        "propostas/comparar/<uuid:quote_id>/criterios/",
        protected(ProposalCriteriaView.as_view()),
        name="proposal-criteria",
    ),
    path(
        "propostas/<uuid:proposal_id>/",
        protected(
            ProposalDetailView.as_view(
                template_name="bidxchange/institution/proposals/detail.html"
            )
        ),
        name="proposal-detail",
    ),
    path(
        "propostas/<uuid:proposal_id>/selecionar/",
        protected(ProposalSelectView.as_view()),
        name="proposal-select",
    ),
    path(
        "fornecedores/favoritos/",
        protected(
            FavoritesView.as_view(
                template_name="bidxchange/institution/quotes/favorites.html"
            )
        ),
        name="favorites",
    ),
    path(
        "fornecedores/favoritos/<uuid:supplier_id>/alternar/",
        protected(FavoriteToggleView.as_view()),
        name="favorite-toggle",
    ),
    path(
        "fornecedores/favoritos/<uuid:supplier_id>/remover/",
        protected(FavoriteRemoveView.as_view()),
        name="favorite-remove",
    ),
    path(
        "fornecedores/avaliacoes/",
        protected(
            RatingsView.as_view(
                template_name="bidxchange/institution/proposals/ratings.html"
            )
        ),
        name="ratings",
    ),
    path(
        "fornecedores/avaliacoes/<uuid:quote_id>/",
        protected(
            RatingCreateView.as_view(
                template_name="bidxchange/institution/proposals/review_form.html"
            )
        ),
        name="rating-create",
    ),
    path(
        "votacoes/",
        protected(
            VotesView.as_view(template_name="bidxchange/institution/quotes/votes.html")
        ),
        name="votes",
    ),
    path(
        "votacoes/nova/<uuid:quote_id>/",
        protected(
            PollCreateView.as_view(
                template_name="bidxchange/institution/quotes/poll_form.html"
            )
        ),
        name="poll-create",
    ),
    path(
        "votacoes/<uuid:poll_id>/",
        protected(
            PollDetailView.as_view(
                template_name="bidxchange/institution/quotes/poll_detail.html"
            )
        ),
        name="poll-detail",
    ),
    path(
        "mensagens/",
        protected(
            InboxView.as_view(template_name="bidxchange/institution/chat/inbox.html")
        ),
        name="chat-inbox",
    ),
    path(
        "mensagens/<uuid:conversation_id>/",
        protected(
            ThreadView.as_view(template_name="bidxchange/institution/chat/inbox.html")
        ),
        name="chat-thread",
    ),
    path(
        "notificacoes/",
        protected(
            NotificationsView.as_view(
                template_name="bidxchange/institution/core/notifications.html"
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
        "suporte/",
        protected(
            SupportView.as_view(
                template_name="bidxchange/institution/core/support.html"
            )
        ),
        name="support",
    ),
    path(
        "conta/perfil/",
        protected(
            ProfileView.as_view(
                template_name="bidxchange/institution/account/profile.html"
            )
        ),
        name="profile",
    ),
    path(
        "conta/equipe/",
        protected(
            TeamView.as_view(template_name="bidxchange/institution/account/team.html")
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
                template_name=(
                    "bidxchange/institution/account/password_change_form.html"
                ),
                success_url=reverse_lazy("institution:password-change-done"),
                extra_context=password_context,
            )
        ),
        name="password-change",
    ),
    path(
        "conta/seguranca/senha/alterada/",
        protected(
            auth_views.PasswordChangeDoneView.as_view(
                template_name=(
                    "bidxchange/institution/account/password_change_done.html"
                ),
                extra_context=password_context,
            )
        ),
        name="password-change-done",
    ),
]
