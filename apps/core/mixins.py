"""Mixins compartilhados pelas páginas autenticadas da aplicação."""

from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.views.generic import TemplateView

from apps.accounts.membership import available_memberships, get_active_membership
from apps.accounts.models import Organization


class WorkspaceView(LoginRequiredMixin, TemplateView):
    """Base segura e consistente para páginas do espaço de trabalho."""

    active_section = ""
    page_title = "BidXchange"
    page_description = ""

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        membership = get_active_membership(self.request)
        if membership:
            privilege = membership.role_label
        elif self.request.user.is_superuser:
            privilege = "Administrador do sistema"
        else:
            privilege = self.request.user.get_account_type_display()
        context.update(
            {
                "active_section": self.active_section,
                "page_title": self.page_title,
                "page_description": self.page_description,
                "workspace_membership": membership,
                "workspace_memberships": list(available_memberships(self.request.user)),
                "workspace_privilege": privilege,
                "can_view_reports": bool(
                    self.request.user.is_staff
                    and (
                        membership is None
                        or membership.organization.kind == Organization.Kind.INSTITUTION
                    )
                ),
                "unread_count": self.get_unread_count(membership),
            }
        )
        return context

    def get_unread_count(self, membership):
        """Expose the notification badge consistently on every workspace page."""

        from django.db.models import Q

        from .models import Notification

        query = Q(recipient=self.request.user)
        if membership:
            query |= Q(organization=membership.organization)
        return (
            Notification.objects.filter(query, read_at__isnull=True).distinct().count()
        )


class StaffWorkspaceView(WorkspaceView):
    """Exija autenticação e privilégio de equipe no servidor."""

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and not request.user.is_staff:
            raise PermissionDenied
        membership = get_active_membership(request)
        if (
            request.user.is_authenticated
            and membership
            and membership.organization.kind != Organization.Kind.INSTITUTION
        ):
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)
