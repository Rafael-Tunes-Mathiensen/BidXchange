"""Cadastro, perfil e administração segura da equipe."""

import logging

from django.contrib import messages
from django.core.exceptions import ObjectDoesNotExist, PermissionDenied
from django.http import Http404
from django.shortcuts import redirect
from django.utils import timezone

from accounts.dtos import TeamInvitationRequestDTO
from accounts.forms import (
    MANAGEABLE_ROLE_CHOICES,
    TeamMemberAddForm,
    TeamRoleForm,
)
from accounts.membership import get_active_membership
from accounts.policies import can_manage_team
from accounts.selectors import get_team_page_data
from bidxchange.selectors.team import get_pending_invitation
from bidxchange.services import team as team_service
from bidxchange.views.workspace import WorkspaceView

logger = logging.getLogger(__name__)


class TeamView(WorkspaceView):
    """Permita que somente o proprietário administre sua própria equipe."""

    template_name = "bidxchange/account/team.html"
    active_section = "team"
    page_title = "Equipe e permissões"
    page_description = "Controle acessos e responsabilidades da sua organização."

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return super().dispatch(request, *args, **kwargs)
        self.active_membership = self.get_active_membership()
        return super().dispatch(request, *args, **kwargs)

    def get_active_membership(self):
        organization_id = self.request.GET.get("organization")
        if self.request.method == "POST":
            organization_id = self.request.POST.get("organization")
        membership = get_active_membership(
            self.request,
            organization_id=organization_id,
            strict=organization_id is not None,
        )
        expected_kind = getattr(self.request, "workspace_organization_kind", None)
        if (
            membership is not None
            and expected_kind is not None
            and membership.organization.kind != expected_kind
        ):
            raise PermissionDenied
        return membership

    @property
    def can_manage_team(self):
        return can_manage_team(self.active_membership)

    def get_team_url(self):
        if not self.active_membership:
            return self.request.path
        organization_id = self.active_membership.organization_id
        return f"{self.request.path}?organization={organization_id}"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        team_data = get_team_page_data(
            user=self.request.user,
            organization_id=(
                self.active_membership.organization_id
                if self.active_membership
                else None
            ),
            include_email=self.can_manage_team,
        )
        if self.active_membership:
            context.update(
                {
                    "workspace_membership": self.active_membership,
                    "workspace_privilege": self.active_membership.role_label,
                }
            )

        context.update(
            {
                "active_membership": self.active_membership,
                **team_data,
                "now": timezone.now(),
                "can_manage_team": self.can_manage_team,
                "manageable_roles": MANAGEABLE_ROLE_CHOICES,
                "add_member_form": getattr(
                    self,
                    "add_member_form",
                    TeamMemberAddForm(
                        organization=(
                            self.active_membership.organization
                            if self.active_membership
                            else None
                        )
                    ),
                ),
            }
        )
        return context

    def require_team_management(self):
        if not self.can_manage_team:
            raise PermissionDenied

    def post(self, request, *args, **kwargs):
        self.require_team_management()
        action = request.POST.get("action")

        if action == "add":
            return self.add_member()
        if action == "change-role":
            return self.change_role()
        if action == "deactivate":
            return self.deactivate_member()
        if action == "reactivate":
            return self.reactivate_member()
        if action == "remove":
            return self.remove_member()
        if action == "resend-invitation":
            return self.resend_invitation()
        if action == "cancel-invitation":
            return self.cancel_invitation()
        raise Http404("Ação não encontrada.")

    def add_member(self):
        organization = self.active_membership.organization
        form = TeamMemberAddForm(self.request.POST, organization=organization)
        if not form.is_valid():
            self.add_member_form = form
            return self.render_to_response(self.get_context_data())

        try:
            team_service.invite_team_member(
                organization=organization,
                invitation_request=TeamInvitationRequestDTO.from_cleaned_data(
                    form.cleaned_data
                ),
                invited_by=self.request.user,
                site_origin=self.request.build_absolute_uri("/"),
                ip_address=self.request.META.get("REMOTE_ADDR") or None,
            )
        except Exception:
            logger.exception(
                "Falha ao enviar convite da organização %s", organization.pk
            )
            messages.error(
                self.request,
                "O convite ficou pendente, mas o e-mail não pode ser enviado agora. "
                "Tente reenviar.",
            )
            return redirect(self.get_team_url())

        messages.success(self.request, "Convite enviado por e-mail com sucesso.")
        return redirect(self.get_team_url())

    def get_target_invitation(self, invitation_id):
        try:
            return get_pending_invitation(
                invitation_id=invitation_id,
                organization=self.active_membership.organization,
            )
        except ObjectDoesNotExist as exc:
            raise Http404("Convite não encontrado.") from exc

    def resend_invitation(self):
        invitation = self.get_target_invitation(self.request.POST.get("invitation"))
        try:
            team_service.resend_team_invitation(
                invitation=invitation,
                invited_by=self.request.user,
                site_origin=self.request.build_absolute_uri("/"),
                ip_address=self.request.META.get("REMOTE_ADDR") or None,
            )
        except Exception:
            logger.exception("Falha ao reenviar convite %s", invitation.pk)
            messages.error(self.request, "Não foi possível reenviar o convite agora.")
            return redirect(self.get_team_url())

        messages.success(self.request, "Convite reenviado com um novo link seguro.")
        return redirect(self.get_team_url())

    def cancel_invitation(self):
        invitation = self.get_target_invitation(self.request.POST.get("invitation"))
        team_service.cancel_team_invitation(
            invitation=invitation,
            actor=self.request.user,
            ip_address=self.request.META.get("REMOTE_ADDR") or None,
        )
        messages.success(self.request, "Convite cancelado.")
        return redirect(self.get_team_url())

    def change_role(self):
        form = TeamRoleForm(self.request.POST)
        if not form.is_valid():
            messages.error(self.request, "Selecione um cargo válido.")
            return redirect(self.get_team_url())

        try:
            membership = team_service.change_member_role(
                membership_id=self.request.POST.get("membership"),
                organization=self.active_membership.organization,
                role=form.cleaned_data["role"],
                actor=self.request.user,
                ip_address=self.request.META.get("REMOTE_ADDR") or None,
            )
        except ObjectDoesNotExist as exc:
            raise Http404("Membro não encontrado.") from exc

        self.notify_member(membership, "role_changed")

        messages.success(self.request, "Cargo do membro atualizado.")
        return redirect(self.get_team_url())

    def deactivate_member(self):
        try:
            membership = team_service.set_member_active(
                membership_id=self.request.POST.get("membership"),
                organization=self.active_membership.organization,
                is_active=False,
                actor=self.request.user,
                ip_address=self.request.META.get("REMOTE_ADDR") or None,
            )
        except ObjectDoesNotExist as exc:
            raise Http404("Membro não encontrado.") from exc

        self.notify_member(membership, "deactivated")

        messages.success(self.request, "Acesso do membro desativado.")
        return redirect(self.get_team_url())

    def reactivate_member(self):
        try:
            membership = team_service.set_member_active(
                membership_id=self.request.POST.get("membership"),
                organization=self.active_membership.organization,
                is_active=True,
                actor=self.request.user,
                ip_address=self.request.META.get("REMOTE_ADDR") or None,
            )
        except ObjectDoesNotExist as exc:
            raise Http404("Membro não encontrado.") from exc

        self.notify_member(membership, "reactivated")
        messages.success(self.request, "Acesso do membro reativado.")
        return redirect(self.get_team_url())

    def remove_member(self):
        try:
            membership = team_service.remove_team_member(
                membership_id=self.request.POST.get("membership"),
                organization=self.active_membership.organization,
                actor=self.request.user,
                ip_address=self.request.META.get("REMOTE_ADDR") or None,
            )
        except ObjectDoesNotExist as exc:
            raise Http404("Membro não encontrado.") from exc

        self.notify_member(membership, "removed")
        messages.success(self.request, "Membro removido da equipe.")
        return redirect(self.get_team_url())

    def notify_member(self, membership, action):
        try:
            team_service.notify_team_access_change(
                membership=membership,
                action=action,
            )
        except Exception:
            logger.exception(
                "Falha ao avisar membro %s sobre a alteração %s",
                membership.user_id,
                action,
            )
            messages.warning(
                self.request,
                "A alteração foi aplicada, mas o aviso por e-mail não pode ser "
                "enviado agora.",
            )
