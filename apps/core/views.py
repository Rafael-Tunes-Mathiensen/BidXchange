"""Paginas publicas e fluxos transversais do BidXchange."""

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db import DatabaseError, connection
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views import View
from django.views.decorators.http import require_GET
from django.views.generic import TemplateView

from apps.accounts.membership import get_active_membership
from apps.accounts.models import Organization
from apps.core.forms import SupportRequestForm
from apps.core.models import AuditEvent, Notification, SupportRequest
from apps.core.selectors import dashboard_data
from apps.core.services import record_audit
from apps.quotes.models import Quote
from apps.workspace import StaffWorkspaceView, WorkspaceView


def page_not_found(request, exception=None):
    """Renderize uma recuperacao de rota segura e coerente com a plataforma."""

    return render(
        request,
        "404.html",
        {"requested_path": request.path},
        status=404,
    )


def permission_denied(request, exception=None):
    return render(request, "403.html", status=403)


def server_error(request):
    return render(request, "500.html", status=500)


class HomeView(TemplateView):
    template_name = "core/home.html"


class PublicSupportView(TemplateView):
    template_name = "core/support_public.html"


class TermsView(TemplateView):
    template_name = "core/terms.html"


class PrivacyView(TemplateView):
    template_name = "core/privacy.html"


class SystemStatusView(TemplateView):
    template_name = "core/system_status.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
        except DatabaseError:
            available = False
        else:
            available = True
        context["system_available"] = available
        return context


class DashboardView(WorkspaceView):
    template_name = "core/dashboard.html"
    active_section = "dashboard"
    page_title = "Visão geral"
    page_description = "Acompanhe prazos, propostas e decisões da sua organização."

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(dashboard_data(context.get("workspace_membership")))
        context["today"] = timezone.localdate()
        return context


class NotificationsView(WorkspaceView):
    template_name = "core/notifications.html"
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
        return redirect("core:notifications")


class NotificationOpenView(LoginRequiredMixin, View):
    """Abra uma notificacao autorizada e registre a leitura no mesmo clique."""

    def get(self, request, notification_id):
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
            target_url = reverse("core:notifications")
        return redirect(target_url)


class SupportView(WorkspaceView):
    template_name = "core/support.html"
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
        return redirect("core:support-requests")


class ReportsView(StaffWorkspaceView):
    template_name = "workspace/section.html"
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
                "section_base_template": "core/workspace_base.html",
            }
        )
        return context


@require_GET
def health_check(request):
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
    except DatabaseError:
        return JsonResponse({"status": "unavailable"}, status=503)
    return JsonResponse({"status": "ok"})
