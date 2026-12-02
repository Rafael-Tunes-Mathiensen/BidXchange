"""Visão geral, notificações e suporte das organizações."""

from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import ObjectDoesNotExist
from django.http import Http404, HttpResponse
from django.shortcuts import redirect
from django.urls import reverse
from django.utils import timezone
from django.utils.cache import add_never_cache_headers
from django.utils.http import (
    content_disposition_header,
    url_has_allowed_host_and_scheme,
)
from django.views import View

from accounts.membership import get_active_membership
from accounts.models import Organization
from bidxchange.forms.core import SupportRequestForm
from bidxchange.routing import workspace_reverse
from bidxchange.selectors import core as core_selectors
from bidxchange.services import core as core_service
from bidxchange.views.pagination import paginate
from bidxchange.views.workspace import WorkspaceView


class DashboardView(WorkspaceView):
    template_name = "bidxchange/core/dashboard.html"
    active_section = "dashboard"
    page_title = "Visão geral"
    page_description = "Acompanhe prazos, propostas e decisões da sua organização."

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            core_selectors.dashboard_data(context.get("workspace_membership"))
        )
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
        page, page_query_prefix = paginate(
            self.request,
            core_selectors.list_notifications(
                user=self.request.user,
                organization=organization,
            ).order_by("-created_at", "-pk"),
        )
        context["notifications"] = page.object_list
        context["page_obj"] = page
        context["page_query_prefix"] = page_query_prefix
        context["page_unread_count"] = sum(
            notification.read_at is None for notification in page.object_list
        )
        return context


class NotificationMarkAllReadView(LoginRequiredMixin, View):
    def post(self, request):
        membership = get_active_membership(request)
        organization = membership.organization if membership else None
        core_service.mark_all_notifications_read(
            user=request.user,
            organization=organization,
        )
        messages.success(request, "Notificações marcadas como lidas.")
        return redirect(workspace_reverse(organization, "notifications"))


class NotificationOpenView(LoginRequiredMixin, View):
    """Abra uma notificação autorizada e registre a leitura no mesmo clique."""

    def post(self, request, notification_id):
        membership = get_active_membership(request)
        try:
            notification = core_service.open_notification(
                notification_id=notification_id,
                user=request.user,
                organization=(membership.organization if membership else None),
            )
        except ObjectDoesNotExist as exc:
            raise Http404 from exc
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

    def allows_category_request(self) -> bool:
        membership = get_active_membership(self.request)
        return bool(
            membership and membership.organization.kind == Organization.Kind.SUPPLIER
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            {
                "support_requests": core_selectors.list_support_requests(
                    self.request.user
                ),
                "support_form": getattr(
                    self,
                    "support_form",
                    SupportRequestForm(
                        initial={"response_email": self.request.user.email},
                        allow_category_request=self.allows_category_request(),
                    ),
                ),
            }
        )
        return context

    def post(self, request, *args, **kwargs):
        form = SupportRequestForm(
            request.POST,
            request.FILES,
            allow_category_request=self.allows_category_request(),
        )
        if not form.is_valid():
            self.support_form = form
            return self.render_to_response(self.get_context_data())
        core_service.create_support_request(
            requester=request.user,
            validated_data=form.cleaned_data,
            ip_address=request.META.get("REMOTE_ADDR") or None,
        )
        messages.success(request, "Solicitação de suporte registrada.")
        membership = get_active_membership(request)
        return redirect(workspace_reverse(membership.organization, "support"))


class SupportAttachmentDownloadView(LoginRequiredMixin, View):
    """Entrega o anexo apenas ao solicitante e à equipe BidXchange."""

    def get(self, request, pk):
        try:
            attachment = core_selectors.get_support_attachment_for(request.user, pk)
        except ObjectDoesNotExist as exc:
            raise Http404 from exc
        response = HttpResponse(
            bytes(attachment.content), content_type=attachment.content_type
        )
        response.headers["Content-Disposition"] = content_disposition_header(
            as_attachment=True, filename=attachment.file_name
        )
        response.headers["X-Content-Type-Options"] = "nosniff"
        add_never_cache_headers(response)
        return response
