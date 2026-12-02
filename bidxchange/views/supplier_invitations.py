"""Convites de fornecedores enviados pelas instituições."""

import logging

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect

from accounts.forms import SupplierInvitationForm
from accounts.membership import get_active_membership
from accounts.policies import can_invite_suppliers
from accounts.services import supplier_invitations as invitation_service
from bidxchange.views.workspace import WorkspaceView

logger = logging.getLogger(__name__)


class SupplierInvitationView(WorkspaceView):
    """Permita que solicitantes e administradores convidem fornecedores."""

    template_name = "bidxchange/institution/suppliers/invite.html"
    active_section = "supplier-invitation"
    page_title = "Convidar fornecedor"
    page_description = (
        "Envie um convite por e-mail para um fornecedor se cadastrar no BidXchange."
    )

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            self.membership = get_active_membership(request)
            if not can_invite_suppliers(self.membership):
                raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.setdefault("form", SupplierInvitationForm())
        return context

    def post(self, request, *args, **kwargs):
        form = SupplierInvitationForm(request.POST)
        if not form.is_valid():
            return self.render_to_response(self.get_context_data(form=form))

        try:
            invitation_service.send_supplier_invitation(
                site_origin=request.build_absolute_uri("/"),
                organization=self.membership.organization,
                email=form.cleaned_data["email"],
                invited_by=request.user,
                ip_address=request.META.get("REMOTE_ADDR") or None,
            )
        except invitation_service.SupplierInvitationRateLimited:
            form.add_error(
                None,
                "Limite de convites atingido. Aguarde um pouco e tente novamente.",
            )
            return self.render_to_response(self.get_context_data(form=form), status=429)

        messages.success(request, "Convite enviado ao fornecedor por e-mail.")
        return redirect(request.path)
