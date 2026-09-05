"""Visão geral, notificações, suporte e relatórios autenticados."""

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views import View

from accounts.membership import get_active_membership
from accounts.models import Organization
from bidxchange.forms.core import SupportRequestForm
from bidxchange.models import AuditEvent, Notification, Quote, SupportRequest
from bidxchange.routing import workspace_reverse
from bidxchange.selectors.core import dashboard_data
from bidxchange.services import record_audit
from bidxchange.views.workspace import StaffWorkspaceView, WorkspaceView


class DashboardView(WorkspaceView):
    template_name = "bidxchange/core/dashboard.html"
    active_section = "dashboard"
    page_title = "Visão geral"
    page_description = "Acompanhe prazos, propostas e decisões da sua organização."

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(dashboard_data(context.get("workspace_membership")))
        context["today"] = timezone.localdate()
        return context


class NotificationsView(WorkspaceView):
    template_name = "bidxchange/core/notifications.html"
    active_section = "notifications"
    page_title = "Notificações"
    page_description = "Atualizações importantes de cotações, propostas e equipe."

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        membership = get_active_membership(self.request)
        organization = membership.organization if membership else None
        notifications = (
            Notification.objects.filter(
                Q(recipient=self.request.user) | Q(organization=organization)
            ).distinct()
            if organization
            else Notification.objects.filter(recipient=self.request.user)
        )
        context["notifications"] = notifications
        return context


class NotificationMarkAllReadView(LoginRequiredMixin, View):
    def post(self, request):
        membership = get_active_membership(request)
        organization = membership.organization if membership else None
        query = Q(recipient=request.user)
        if organization:
            query |= Q(organization=organization)
        Notification.objects.filter(query, read_at__isnull=True).update(
            read_at=timezone.now()
        )
        messages.success(request, "Notificações marcadas como lidas.")
        return redirect(workspace_reverse(organization, "notifications"))


class NotificationOpenView(LoginRequiredMixin, View):
    """Abra uma notificação autorizada e registre a leitura no mesmo clique."""

    def post(self, request, notification_id):
        membership = get_active_membership(request)
        query = Q(recipient=request.user)
        if membership:
            query |= Q(organization=membership.organization)
        notification = get_object_or_404(Notification, query, pk=notification_id)
        if notification.read_at is None:
            notification.read_at = timezone.now()
            notification.save(update_fields=["read_at", "updated_at"])
        target_url = notification.target_url
        if not target_url or not url_has_allowed_host_and_scheme(
            target_url,
            allowed_hosts={request.get_host()},
            require_https=request.is_secure(),
        ):
            if membership:
                target_url = workspace_reverse(
                    membership.organization,
                    "notifications",
                )
            else:
                target_url = reverse("core:workspace-entry")
        return redirect(target_url)


class SupportView(WorkspaceView):
    template_name = "bidxchange/core/support.html"
    active_section = "support"
    page_title = "Suporte"
    page_description = "Registre e acompanhe solicitações de suporte."

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            {
                "support_requests": SupportRequest.objects.filter(
                    requester=self.request.user
                ),
                "support_form": getattr(
                    self,
                    "support_form",
                    SupportRequestForm(
                        initial={"response_email": self.request.user.email}
                    ),
                ),
            }
        )
        return context

    def post(self, request, *args, **kwargs):
        form = SupportRequestForm(request.POST)
        if not form.is_valid():
            self.support_form = form
            return self.render_to_response(self.get_context_data())
        support_request = form.save(commit=False)
        support_request.requester = request.user
        support_request.save()
        record_audit(
            actor=request.user,
            action="support.requested",
            target_type="core.SupportRequest",
            target_id=support_request.pk,
            request=request,
        )
        messages.success(request, "Solicitação de suporte registrada.")
        membership = get_active_membership(request)
        return redirect(workspace_reverse(membership.organization, "support"))


class ReportsView(StaffWorkspaceView):
    template_name = "bidxchange/workspace/section.html"
    active_section = "reports"
    page_title = "Relatórios e auditoria"
    page_description = "Indicadores administrativos calculados em tempo real."

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            {
                "eyebrow": "Administração",
                "primary_label": "Abrir Django Admin",
                "primary_url": reverse("admin:index"),
                "columns": ("Indicador", "Valor", "Atualização", "Fonte"),
                "rows": (
                    {
                        "cells": (
                            "Organizações ativas",
                            str(Organization.objects.filter(is_active=True).count()),
                            "Agora",
                            "PostgreSQL",
                        ),
                        "status": "Atualizado",
                        "tone": "success",
                    },
                    {
                        "cells": (
                            "Cotações abertas",
                            str(Quote.objects.filter(status=Quote.Status.OPEN).count()),
                            "Agora",
                            "PostgreSQL",
                        ),
                        "status": "Atualizado",
                        "tone": "success",
                    },
                    {
                        "cells": (
                            "Eventos de auditoria",
                            str(AuditEvent.objects.count()),
                            "Agora",
                            "PostgreSQL",
                        ),
                        "status": "Atualizado",
                        "tone": "success",
                    },
                ),
                "is_demonstrative": False,
                "section_base_template": context["workspace_base_template"],
            }
        )
        return context
