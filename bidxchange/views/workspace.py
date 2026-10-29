"""Camada de apresentação compartilhada pelo espaço de trabalho."""

from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.views.generic import TemplateView

from accounts.membership import get_active_membership
from accounts.selectors import list_available_memberships
from bidxchange.routing import (
    redirect_to_workspace,
    workspace_reverse,
    workspace_routes,
)
from bidxchange.selectors import core as core_selectors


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
                "workspace_memberships": list_available_memberships(self.request.user),
                "workspace_privilege": privilege,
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

        return core_selectors.count_unread_notifications(
            user=self.request.user,
            organization=membership.organization if membership else None,
        )


class SectionView(WorkspaceView):
    """Base de apresentação para listagens tabulares do espaço de trabalho."""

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


SYSTEM_ADMIN_BASE_TEMPLATE = "bidxchange/system_admin/base.html"


class SystemAdminView(LoginRequiredMixin, TemplateView):
    """Base da área da equipe BidXchange, sem recursos de organizações."""

    active_section = ""
    page_title = "Administração"
    page_description = ""

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and not request.user.is_staff:
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            {
                "active_section": self.active_section,
                "page_title": self.page_title,
                "page_description": self.page_description,
                "workspace_privilege": "Administrador do sistema",
                "workspace_base_template": SYSTEM_ADMIN_BASE_TEMPLATE,
                # O canal em tempo real recusa contas da equipe.
                "ENABLE_REALTIME": False,
            }
        )
        return context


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
        if request.user.is_authenticated and (
            request.user.is_staff or get_active_membership(request) is not None
        ):
            return redirect_to_workspace(request)
        return super().dispatch(request, *args, **kwargs)
