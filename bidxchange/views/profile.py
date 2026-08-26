"""Cadastro, perfil e administracao segura da equipe."""

import logging

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect
from django.utils import timezone

from accounts.emails import send_organization_email_verification
from accounts.forms import OrganizationProfileForm
from accounts.membership import get_active_membership
from accounts.models import (
    OrganizationEmailVerificationToken,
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
                "pending_email_verification": (
                    OrganizationEmailVerificationToken.objects.filter(
                        organization=organization,
                        used_at__isnull=True,
                        expires_at__gt=timezone.now(),
                    ).first()
                    if organization
                    else None
                ),
            }
        )
        return context

    def post(self, request, *args, **kwargs):
        membership = self.get_organization_membership()
        if not membership or membership.role != OrganizationMembership.Role.OWNER:
            raise PermissionDenied

        current_email = membership.organization.email
        form = OrganizationProfileForm(request.POST, instance=membership.organization)
        if not form.is_valid():
            self.profile_form = form
            return self.render_to_response(self.get_context_data())

        organization = membership.organization
        requested_email = form.cleaned_data["email"]
        email_changed = requested_email.casefold() != current_email.casefold()
        organization = form.save(commit=False)
        if email_changed:
            organization.email = current_email
        organization.save()
        AuditEvent.objects.create(
            actor=request.user,
            action="organization.updated",
            target_type="accounts.Organization",
            target_id=str(organization.pk),
        )
        if email_changed:
            try:
                sent = send_organization_email_verification(
                    request=request,
                    organization=organization,
                    email=requested_email,
                    requested_by=request.user,
                )
            except Exception:
                logger.exception(
                    "Falha ao enviar confirmacao do e-mail da organizacao %s",
                    organization.pk,
                )
                messages.warning(
                    request,
                    "Os dados foram atualizados, mas nao foi possivel enviar a "
                    "confirmacao do novo e-mail agora.",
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
                        "Ja existe uma confirmacao pendente para este e-mail.",
                    )
        else:
            messages.success(request, "Dados da organizacao atualizados.")
        return redirect(self.workspace_reverse("profile"))
