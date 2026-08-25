"""Cadastro, perfil e administracao segura da equipe."""

import logging

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect

from accounts.forms import (
    OrganizationProfileForm,
)
from accounts.membership import get_active_membership
from accounts.models import (
    OrganizationMembership,
)
from accounts.policies import can_manage_team
from bidxchange.models import AuditEvent
from bidxchange.views.workspace import WorkspaceView

logger = logging.getLogger(__name__)


class ProfileView(WorkspaceView):
    template_name = "bidxchange/account/profile.html"
    active_section = "profile"
    page_title = "Perfil da organizacao"
    page_description = "Dados cadastrais, preferencias e seguranca da conta."

    def get_organization_membership(self):
        return get_active_membership(self.request)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        membership = self.get_organization_membership()
        organization = membership.organization if membership else None
        can_edit_profile = can_manage_team(membership)
        profile_form = getattr(
            self,
            "profile_form",
            OrganizationProfileForm(instance=organization),
        )
        if not can_edit_profile:
            for field in profile_form.fields.values():
                field.disabled = True

        context.update(
            {
                "profile_membership": membership,
                "organization": organization,
                "can_edit_profile": can_edit_profile,
                "profile_form": profile_form,
                "team_size": (
                    organization.memberships.filter(is_active=True).count()
                    if organization
                    else 0
                ),
            }
        )
        return context

    def post(self, request, *args, **kwargs):
        membership = self.get_organization_membership()
        if not membership or membership.role != OrganizationMembership.Role.OWNER:
            raise PermissionDenied

        form = OrganizationProfileForm(request.POST, instance=membership.organization)
        if not form.is_valid():
            self.profile_form = form
            return self.render_to_response(self.get_context_data())

        organization = form.save()
        AuditEvent.objects.create(
            actor=request.user,
            action="organization.updated",
            target_type="accounts.Organization",
            target_id=str(organization.pk),
        )
        messages.success(request, "Dados da organizacao atualizados.")
        return redirect(self.workspace_reverse("profile"))
