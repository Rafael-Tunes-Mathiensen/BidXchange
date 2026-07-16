"""Mixins compartilhados pelas páginas autenticadas da aplicação."""

from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.views.generic import TemplateView


class WorkspaceView(LoginRequiredMixin, TemplateView):
    """Base segura e consistente para páginas do espaço de trabalho."""

    active_section = ""
    page_title = "BidXchange"
    page_description = ""

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        membership = (
            self.request.user.organization_memberships.filter(
                is_active=True,
                organization__is_active=True,
            )
            .select_related("organization")
            .order_by("organization__legal_name")
            .first()
        )
        if self.request.user.is_superuser:
            privilege = "Administrador do sistema"
        elif membership:
            privilege = membership.get_role_display()
        else:
            privilege = self.request.user.get_account_type_display()
        context.update(
            {
                "active_section": self.active_section,
                "page_title": self.page_title,
                "page_description": self.page_description,
                "workspace_membership": membership,
                "workspace_privilege": privilege,
            }
        )
        return context


class StaffWorkspaceView(WorkspaceView):
    """Exija autenticação e privilégio de equipe no servidor."""

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and not request.user.is_staff:
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)
