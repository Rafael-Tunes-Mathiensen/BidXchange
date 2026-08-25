"""Camada de apresentação compartilhada pelo espaço de trabalho."""

from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.views.generic import TemplateView

from accounts.membership import available_memberships, get_active_membership
from bidxchange.routing import (
    redirect_to_workspace,
    workspace_reverse,
    workspace_routes,
)


class WorkspaceView(LoginRequiredMixin, TemplateView):
    """Base segura e consistente para páginas do espaço de trabalho."""

    active_section = ""
    page_title = "BidXchange"
    page_description = ""

    def workspace_reverse(self, route_name, *, kwargs=None):
        membership = get_active_membership(self.request)
        if membership is None:
            raise PermissionDenied
        return workspace_reverse(
            membership.organization,
            route_name,
            kwargs=kwargs,
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        membership = get_active_membership(self.request)
        if self.request.user.is_superuser:
            privilege = "Administrador do sistema"
        elif membership:
            privilege = membership.role_label
        else:
            privilege = "Sem organização ativa"
        context.update(
            {
                "active_section": self.active_section,
                "page_title": self.page_title,
                "page_description": self.page_description,
                "workspace_membership": membership,
                "workspace_memberships": list(available_memberships(self.request.user)),
                "workspace_privilege": privilege,
                "can_view_reports": self.request.user.is_staff,
                "unread_count": self.get_unread_count(membership),
                "workspace_base_template": (
                    f"bidxchange/{self.request.resolver_match.namespace}/base.html"
                ),
                "workspace_routes": workspace_routes(
                    self.request.resolver_match.namespace
                ),
            }
        )
        return context

    def get_unread_count(self, membership):
        """Expose the notification badge consistently on every workspace page."""

        from django.db.models import Q

        from bidxchange.models import Notification

        query = Q(recipient=self.request.user)
        if membership:
            query |= Q(organization=membership.organization)
        return (
            Notification.objects.filter(query, read_at__isnull=True).distinct().count()
        )


class SectionView(WorkspaceView):
    """Base de apresentacao para listagens tabulares do espaco de trabalho."""

    template_name = "bidxchange/workspace/section.html"
    section_base_template = "bidxchange/workspace/base.html"
    eyebrow = "Área de trabalho"
    primary_label = ""
    primary_url_name = ""
    columns = ()
    rows = ()
    empty_message = "Nenhum registro encontrado."

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            {
                "eyebrow": self.eyebrow,
                "primary_label": self.primary_label,
                "primary_url_name": self.primary_url_name,
                "columns": self.columns,
                "rows": self.rows,
                "empty_message": self.empty_message,
                "is_demonstrative": False,
                "section_base_template": self.section_base_template,
            }
        )
        return context


class StaffWorkspaceView(WorkspaceView):
    """Exija autenticação e privilégio de equipe no servidor."""

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and not request.user.is_staff:
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)


class WorkspaceEntryView(LoginRequiredMixin, TemplateView):
    """Encaminhe o usuário autenticado para a página inicial do seu perfil."""

    def get(self, request, *args, **kwargs):
        return redirect_to_workspace(request)


class WorkspaceSectionEntryView(LoginRequiredMixin, TemplateView):
    """Encaminhe links públicos para uma seção no espaço correto."""

    route_name = "dashboard"

    def get(self, request, *args, **kwargs):
        return redirect_to_workspace(request, self.route_name)


class WorkspaceUnavailableView(LoginRequiredMixin, TemplateView):
    """Explique o estado de contas autenticadas sem uma organização ativa."""

    template_name = "bidxchange/workspace/unavailable.html"

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and get_active_membership(request) is not None:
            return redirect_to_workspace(request)
        return super().dispatch(request, *args, **kwargs)
