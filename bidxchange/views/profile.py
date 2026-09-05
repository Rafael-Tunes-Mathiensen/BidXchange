"""Cadastro, perfil e administração segura da equipe."""

import logging

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect

from accounts.forms import OrganizationProfileForm
from accounts.membership import get_active_membership
from accounts.models import OrganizationMembership
from accounts.policies import can_manage_team
from accounts.services.verification import send_organization_email_verification
from bidxchange.selectors.profile import get_profile_summary
from bidxchange.services import profile as profile_service
from bidxchange.views.workspace import WorkspaceView

logger = logging.getLogger(__name__)


class ProfileView(WorkspaceView):
    template_name = "bidxchange/account/profile.html"
    active_section = "profile"
    page_title = "Perfil da organização"
    page_description = "Dados cadastrais, preferências e segurança da conta."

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
        profile_summary = get_profile_summary(organization)

        context.update(
            {
                "profile_membership": membership,
                "organization": organization,
                "can_edit_profile": can_edit_profile,
                "profile_form": profile_form,
                **profile_summary,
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

        organization, requested_email = profile_service.update_organization_profile(
            organization=membership.organization,
            validated_data=form.cleaned_data,
            actor=request.user,
            ip_address=request.META.get("REMOTE_ADDR") or None,
        )
        if requested_email:
            try:
                sent = send_organization_email_verification(
                    organization=organization,
                    email=requested_email,
                    requested_by=request.user,
                    site_origin=request.build_absolute_uri("/"),
                )
            except Exception:
                logger.exception(
                    "Falha ao enviar confirmação do e-mail da organização %s",
                    organization.pk,
                )
                messages.warning(
                    request,
                    "Os dados foram atualizados, mas não foi possível enviar a "
                    "confirmação do novo e-mail agora.",
                )
            else:
                if sent:
                    messages.success(
                        request,
                        "Os dados foram atualizados. Confirme o novo e-mail para "
                        "concluir a troca.",
                    )
                else:
                    messages.info(
                        request,
                        "Já existe uma confirmação pendente para este e-mail.",
                    )
        else:
            messages.success(request, "Dados da organização atualizados.")
        return redirect(self.workspace_reverse("profile"))
