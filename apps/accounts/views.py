"""Cadastro, perfil e administracao segura da equipe."""

import uuid

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import Http404
from django.shortcuts import redirect
from django.views.generic import TemplateView

from apps.core.mixins import WorkspaceView

from .forms import MANAGEABLE_ROLE_CHOICES, TeamMemberAddForm, TeamRoleForm
from .models import OrganizationMembership


class SignupChoiceView(TemplateView):
    template_name = "accounts/signup_choice.html"


class SignupPreviewView(TemplateView):
    """Apresente o formulario previsto sem persistir um dominio inexistente."""

    template_name = "accounts/signup_preview.html"


class ProfileView(WorkspaceView):
    template_name = "accounts/profile.html"
    active_section = "profile"
    page_title = "Perfil da organizacao"
    page_description = "Dados cadastrais, preferencias e seguranca da conta."


class TeamView(WorkspaceView):
    """Permita que somente o proprietario administre sua propria equipe."""

    template_name = "accounts/team.html"
    active_section = "team"
    page_title = "Equipe e permissoes"
    page_description = "Controle acessos e responsabilidades da sua organizacao."

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return super().dispatch(request, *args, **kwargs)
        self.active_membership = self.get_active_membership()
        return super().dispatch(request, *args, **kwargs)

    def get_active_membership(self):
        memberships = (
            self.request.user.organization_memberships.filter(
                is_active=True,
                organization__is_active=True,
            )
            .select_related("organization")
            .order_by("organization__legal_name")
        )
        organization_id = self.request.GET.get("organization")
        if self.request.method == "POST":
            organization_id = self.request.POST.get("organization")

        if not organization_id:
            return memberships.first()

        try:
            organization_id = uuid.UUID(organization_id)
        except (TypeError, ValueError, AttributeError) as exc:
            raise Http404("Organizacao nao encontrada.") from exc

        membership = memberships.filter(organization_id=organization_id).first()
        if membership is None:
            raise Http404("Organizacao nao encontrada.")
        return membership

    @property
    def can_manage_team(self):
        return bool(
            self.active_membership
            and self.active_membership.role == OrganizationMembership.Role.OWNER
        )

    def get_team_url(self):
        if not self.active_membership:
            return self.request.path
        organization_id = self.active_membership.organization_id
        return f"{self.request.path}?organization={organization_id}"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        memberships = list(
            self.request.user.organization_memberships.filter(
                is_active=True,
                organization__is_active=True,
            )
            .select_related("organization")
            .order_by("organization__legal_name")
        )
        team_members = []
        if self.active_membership:
            team_members = list(
                self.active_membership.organization.memberships.select_related(
                    "user"
                ).order_by("role", "user__username")
            )
            context.update(
                {
                    "workspace_membership": self.active_membership,
                    "workspace_privilege": self.active_membership.get_role_display(),
                }
            )

        context.update(
            {
                "active_membership": self.active_membership,
                "organization_memberships": memberships,
                "team_members": team_members,
                "can_manage_team": self.can_manage_team,
                "manageable_roles": MANAGEABLE_ROLE_CHOICES,
                "add_member_form": getattr(
                    self, "add_member_form", TeamMemberAddForm()
                ),
            }
        )
        return context

    def require_team_management(self):
        if not self.can_manage_team:
            raise PermissionDenied

    def get_target_membership(self, membership_id):
        try:
            membership_id = uuid.UUID(membership_id)
        except (TypeError, ValueError, AttributeError) as exc:
            raise Http404("Membro nao encontrado.") from exc

        return (
            OrganizationMembership.objects.select_for_update()
            .filter(
                id=membership_id,
                organization=self.active_membership.organization,
            )
            .select_related("user")
            .first()
        )

    def post(self, request, *args, **kwargs):
        self.require_team_management()
        action = request.POST.get("action")

        if action == "add":
            return self.add_member()
        if action == "change-role":
            return self.change_role()
        if action == "deactivate":
            return self.deactivate_member()
        raise Http404("Acao nao encontrada.")

    def add_member(self):
        form = TeamMemberAddForm(self.request.POST)
        if not form.is_valid():
            self.add_member_form = form
            return self.render_to_response(self.get_context_data())

        with transaction.atomic():
            membership, created = (
                OrganizationMembership.objects.select_for_update().get_or_create(
                    organization=self.active_membership.organization,
                    user=form.cleaned_data["identifier"],
                    defaults={
                        "role": form.cleaned_data["role"],
                        "is_active": True,
                    },
                )
            )
            if not created:
                if membership.role == OrganizationMembership.Role.OWNER:
                    raise PermissionDenied
                membership.role = form.cleaned_data["role"]
                membership.is_active = True
                membership.save(update_fields=["role", "is_active", "updated_at"])

        messages.success(self.request, "Membro adicionado a equipe com sucesso.")
        return redirect(self.get_team_url())

    def change_role(self):
        form = TeamRoleForm(self.request.POST)
        if not form.is_valid():
            messages.error(self.request, "Selecione um cargo valido.")
            return redirect(self.get_team_url())

        with transaction.atomic():
            membership = self.get_target_membership(self.request.POST.get("membership"))
            if membership is None:
                raise Http404("Membro nao encontrado.")
            if membership.role == OrganizationMembership.Role.OWNER:
                raise PermissionDenied
            membership.role = form.cleaned_data["role"]
            membership.save(update_fields=["role", "updated_at"])

        messages.success(self.request, "Cargo do membro atualizado.")
        return redirect(self.get_team_url())

    def deactivate_member(self):
        with transaction.atomic():
            membership = self.get_target_membership(self.request.POST.get("membership"))
            if membership is None:
                raise Http404("Membro nao encontrado.")
            if membership.role == OrganizationMembership.Role.OWNER:
                raise PermissionDenied
            membership.is_active = False
            membership.save(update_fields=["is_active", "updated_at"])

        messages.success(self.request, "Acesso do membro desativado.")
        return redirect(self.get_team_url())
