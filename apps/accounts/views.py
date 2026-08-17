"""Cadastro, perfil e administracao segura da equipe."""

import hashlib
import logging
import uuid
from urllib.parse import urlencode

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model, login
from django.contrib.auth import views as auth_views
from django.core.cache import cache
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction
from django.http import Http404, HttpResponseRedirect
from django.shortcuts import redirect
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views import View
from django.views.decorators.cache import never_cache
from django.views.generic import FormView, TemplateView

from apps.core.mixins import WorkspaceView
from apps.core.models import AuditEvent

from .emails import digest_token, send_email_verification, send_team_invitation
from .forms import (
    MANAGEABLE_ROLE_CHOICES,
    EmailAuthenticationForm,
    EmailVerificationResendForm,
    InvitationSignupForm,
    OrganizationProfileForm,
    OrganizationSignupForm,
    TeamMemberAddForm,
    TeamRoleForm,
)
from .membership import available_memberships, get_active_membership
from .models import (
    EmailVerificationToken,
    Organization,
    OrganizationMembership,
    TeamInvitation,
)

logger = logging.getLogger(__name__)


class RateLimitedLoginView(auth_views.LoginView):
    """Throttle repeated authentication failures without disclosing accounts."""

    template_name = "registration/login.html"
    redirect_authenticated_user = True
    authentication_form = EmailAuthenticationForm

    def get_rate_limit_key(self):
        email = self.request.POST.get("username", "").strip().lower()
        remote_address = self.request.META.get("REMOTE_ADDR", "unknown")
        digest = hashlib.sha256(f"{remote_address}|{email}".encode()).hexdigest()
        return f"login-rate:{digest}"

    def dispatch(self, request, *args, **kwargs):
        if request.method == "POST":
            attempts = cache.get(self.get_rate_limit_key(), 0)
            if attempts >= settings.LOGIN_RATE_LIMIT:
                self.rate_limited = True
                form = self.get_form()
                form.add_error(
                    None,
                    "Muitas tentativas. Aguarde alguns minutos e tente novamente.",
                )
                return self.form_invalid(form)
        return super().dispatch(request, *args, **kwargs)

    def form_invalid(self, form):
        if not getattr(self, "rate_limited", False):
            key = self.get_rate_limit_key()
            attempts = cache.get(key, 0)
            cache.set(
                key,
                attempts + 1,
                timeout=settings.LOGIN_RATE_WINDOW,
            )
        return super().form_invalid(form)

    def form_valid(self, form):
        cache.delete(self.get_rate_limit_key())
        return super().form_valid(form)


class OrganizationSwitchView(View):
    """Troque com seguranca a organizacao ativa da sessao autenticada."""

    def post(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect("accounts:login")
        if request.user.is_superuser:
            messages.info(
                request,
                "A conta administradora utiliza o acesso global do sistema e não "
                "alterna entre organizações.",
            )
            return redirect("dashboard:index")

        membership = get_active_membership(
            request,
            organization_id=request.POST.get("organization"),
            strict=True,
        )
        messages.success(
            request,
            f"Agora você está atuando como {membership.organization}.",
        )
        return redirect("dashboard:index")


class SignupChoiceView(TemplateView):
    template_name = "accounts/signup_choice.html"


@method_decorator(never_cache, name="dispatch")
class SignupView(FormView):
    """Cadastre uma conta e sua organizacao em uma unica transacao."""

    template_name = "accounts/signup_preview.html"
    form_class = OrganizationSignupForm
    success_url = reverse_lazy("accounts:email-verification-sent")
    organization_kind = None

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            return redirect("dashboard:index")
        return super().dispatch(request, *args, **kwargs)

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["organization_kind"] = self.organization_kind
        return kwargs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        is_institution = self.organization_kind == Organization.Kind.INSTITUTION
        context.update(
            {
                "account_type": (
                    "instituicao de ensino" if is_institution else "empresa fornecedora"
                ),
                "account_label": "Instituicao" if is_institution else "Fornecedor",
            }
        )
        return context

    def form_valid(self, form):
        try:
            user = form.save()
        except IntegrityError:
            form.add_error(
                None,
                "Nao foi possivel concluir o cadastro. Verifique os dados informados.",
            )
            return self.form_invalid(form)

        AuditEvent.objects.create(
            actor=user,
            action="account.created",
            target_type="accounts.User",
            target_id=str(user.pk),
            metadata={"organization_kind": self.organization_kind},
        )
        self.request.session["pending_verification_email"] = user.email
        try:
            send_email_verification(request=self.request, user=user)
        except Exception:
            logger.exception("Falha ao enviar confirmacao para %s", user.pk)
            messages.warning(
                self.request,
                "A conta foi criada, mas o e-mail nao pode ser enviado agora. "
                "Use a opcao de reenvio.",
            )
        else:
            messages.success(
                self.request,
                "Conta criada. Enviamos um link para confirmar seu e-mail.",
            )
        return super().form_valid(form)


class EmailVerificationSentView(TemplateView):
    template_name = "accounts/email_verification_sent.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["pending_email"] = self.request.session.get(
            "pending_verification_email", ""
        )
        return context


class SecurePasswordResetView(auth_views.PasswordResetView):
    """Use o fluxo nativo do Django e limite disparos repetidos por endereco."""

    template_name = "registration/password_reset_form.html"
    email_template_name = "emails/password_reset.txt"
    html_email_template_name = "emails/password_reset.html"
    subject_template_name = "emails/password_reset_subject.txt"
    success_url = reverse_lazy("accounts:password-reset-done")

    def form_valid(self, form):
        email = form.cleaned_data["email"].strip().lower()
        email_digest = hashlib.sha256(email.encode("utf-8")).hexdigest()
        cache_key = f"password-reset-rate:{email_digest}"
        attempts = cache.get(cache_key, 0)
        limit = settings.PASSWORD_RESET_RATE_LIMIT
        if attempts >= limit:
            return HttpResponseRedirect(self.get_success_url())

        cache.set(
            cache_key,
            attempts + 1,
            timeout=settings.PASSWORD_RESET_RATE_WINDOW,
        )
        return super().form_valid(form)


class EmailVerificationResendView(View):
    """Reenvie sem revelar se o endereco corresponde a uma conta pendente."""

    def post(self, request):
        form = EmailVerificationResendForm(request.POST)
        if form.is_valid():
            email = form.cleaned_data["email"]
            request.session["pending_verification_email"] = email
            user = (
                get_user_model()
                .objects.filter(email__iexact=email, is_active=False)
                .first()
            )
            if user:
                try:
                    send_email_verification(request=request, user=user)
                except Exception:
                    logger.exception("Falha ao reenviar confirmacao para %s", user.pk)
        messages.success(
            request,
            "Se houver uma confirmacao pendente, enviaremos novas instrucoes.",
        )
        return redirect("accounts:email-verification-sent")


class EmailConfirmationView(TemplateView):
    template_name = "accounts/email_confirmation.html"

    def dispatch(self, request, *args, **kwargs):
        self.raw_token = kwargs["token"]
        return super().dispatch(request, *args, **kwargs)

    def get_verification(self, *, lock=False):
        queryset = EmailVerificationToken.objects.select_related("user")
        if lock:
            queryset = queryset.select_for_update()
        return queryset.filter(token_hash=digest_token(self.raw_token)).first()

    @staticmethod
    def is_valid(verification):
        return bool(
            verification
            and verification.used_at is None
            and verification.expires_at > timezone.now()
            and not verification.user.is_active
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        verification = kwargs.get("verification") or self.get_verification()
        context.update(
            {
                "verification_valid": self.is_valid(verification),
                "verification": verification,
            }
        )
        return context

    def post(self, request, *args, **kwargs):
        with transaction.atomic():
            verification = self.get_verification(lock=True)
            if not self.is_valid(verification):
                return self.render_to_response(
                    self.get_context_data(verification=verification), status=400
                )

            now = timezone.now()
            user = verification.user
            user.is_active = True
            user.email_verified_at = now
            user.save(update_fields=["is_active", "email_verified_at"])
            EmailVerificationToken.objects.filter(
                user=user,
                used_at__isnull=True,
            ).update(used_at=now)
            AuditEvent.objects.create(
                actor=user,
                action="account.email_verified",
                target_type="accounts.User",
                target_id=str(user.pk),
            )

        login(request, user)
        request.session.pop("pending_verification_email", None)
        messages.success(request, "E-mail confirmado. Sua conta esta pronta para uso.")
        return redirect("dashboard:index")


class TeamInvitationAcceptView(TemplateView):
    template_name = "accounts/invitation_accept.html"

    def dispatch(self, request, *args, **kwargs):
        self.raw_token = kwargs["token"]
        return super().dispatch(request, *args, **kwargs)

    def get_invitation(self, *, lock=False):
        queryset = TeamInvitation.objects.select_related("organization", "invited_by")
        if lock:
            queryset = queryset.select_for_update(of=("self",))
        return queryset.filter(token_hash=digest_token(self.raw_token)).first()

    @staticmethod
    def is_valid(invitation):
        return bool(
            invitation
            and invitation.accepted_at is None
            and invitation.revoked_at is None
            and invitation.expires_at > timezone.now()
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        invitation = kwargs.get("invitation") or self.get_invitation()
        invitation_valid = self.is_valid(invitation)
        existing_user = None
        if invitation_valid:
            existing_user = (
                get_user_model().objects.filter(email__iexact=invitation.email).first()
            )
        next_query = urlencode({"next": self.request.path})
        context.update(
            {
                "invitation": invitation,
                "invitation_valid": invitation_valid,
                "existing_user": existing_user,
                "invitation_form": kwargs.get("invitation_form")
                or (
                    InvitationSignupForm()
                    if invitation_valid and not existing_user
                    else None
                ),
                "login_url": f"{reverse('accounts:login')}?{next_query}",
                "account_mismatch": bool(
                    existing_user
                    and self.request.user.is_authenticated
                    and self.request.user.pk != existing_user.pk
                ),
            }
        )
        return context

    def post(self, request, *args, **kwargs):
        invitation = self.get_invitation()
        if not self.is_valid(invitation):
            return self.render_to_response(
                self.get_context_data(invitation=invitation), status=400
            )

        existing_user = (
            get_user_model().objects.filter(email__iexact=invitation.email).first()
        )
        if existing_user and not existing_user.is_active:
            request.session["pending_verification_email"] = existing_user.email
            messages.info(
                request,
                "Confirme primeiro o e-mail da sua conta e depois abra o "
                "convite novamente.",
            )
            return redirect("accounts:email-verification-sent")
        if existing_user and not request.user.is_authenticated:
            messages.info(request, "Entre com o e-mail convidado para continuar.")
            return redirect(
                f"{reverse('accounts:login')}?{urlencode({'next': request.path})}"
            )
        if existing_user and request.user.pk != existing_user.pk:
            raise PermissionDenied

        form = None
        if not existing_user:
            form = InvitationSignupForm(request.POST)
            if not form.is_valid():
                return self.render_to_response(
                    self.get_context_data(
                        invitation=invitation,
                        invitation_form=form,
                    )
                )

        with transaction.atomic():
            invitation = self.get_invitation(lock=True)
            if not self.is_valid(invitation):
                return self.render_to_response(
                    self.get_context_data(invitation=invitation), status=400
                )

            user = (
                get_user_model().objects.filter(email__iexact=invitation.email).first()
            )
            created_user = user is None
            if created_user:
                user = form.save(commit=False)
                user.email = invitation.email
                user.account_type = (
                    get_user_model().AccountType.INSTITUTION
                    if invitation.organization.kind == Organization.Kind.INSTITUTION
                    else get_user_model().AccountType.SUPPLIER
                )
                user.is_active = True
                user.email_verified_at = timezone.now()
                user.save()
            elif request.user.pk != user.pk:
                raise PermissionDenied
            elif user.email_verified_at is None:
                user.email_verified_at = timezone.now()
                user.save(update_fields=["email_verified_at"])

            membership, _ = OrganizationMembership.objects.get_or_create(
                organization=invitation.organization,
                user=user,
                defaults={"role": invitation.role, "is_active": True},
            )
            if membership.role != OrganizationMembership.Role.OWNER:
                membership.role = invitation.role
                membership.is_active = True
                membership.save(update_fields=["role", "is_active", "updated_at"])

            invitation.accepted_by = user
            invitation.accepted_at = timezone.now()
            invitation.save(update_fields=["accepted_by", "accepted_at", "updated_at"])
            AuditEvent.objects.create(
                actor=user,
                action=(
                    "account.created_from_invitation"
                    if created_user
                    else "team.invitation_accepted"
                ),
                target_type="accounts.Organization",
                target_id=str(invitation.organization_id),
                metadata={"invitation_id": str(invitation.pk)},
            )

        if created_user:
            login(request, user)
        messages.success(request, f"Voce agora faz parte de {invitation.organization}.")
        return redirect("dashboard:index")


class ProfileView(WorkspaceView):
    template_name = "accounts/profile.html"
    active_section = "profile"
    page_title = "Perfil da organizacao"
    page_description = "Dados cadastrais, preferencias e seguranca da conta."

    def get_organization_membership(self):
        return get_active_membership(self.request)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        membership = self.get_organization_membership()
        organization = membership.organization if membership else None
        can_edit_profile = bool(
            membership and membership.role == OrganizationMembership.Role.OWNER
        )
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
        return redirect("accounts:profile")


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
        organization_id = self.request.GET.get("organization")
        if self.request.method == "POST":
            organization_id = self.request.POST.get("organization")
        return get_active_membership(
            self.request,
            organization_id=organization_id,
            strict=organization_id is not None,
        )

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
        memberships = list(available_memberships(self.request.user))
        team_members = []
        pending_invitations = []
        if self.active_membership:
            team_members = list(
                self.active_membership.organization.memberships.select_related(
                    "user"
                ).order_by("role", "user__full_name", "user__email")
            )
            pending_invitations = list(
                self.active_membership.organization.team_invitations.filter(
                    accepted_at__isnull=True,
                    revoked_at__isnull=True,
                ).order_by("-sent_at")
            )
            context.update(
                {
                    "workspace_membership": self.active_membership,
                    "workspace_privilege": self.active_membership.role_label,
                }
            )

        context.update(
            {
                "active_membership": self.active_membership,
                "organization_memberships": memberships,
                "team_members": team_members,
                "pending_invitations": pending_invitations,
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
        if action == "resend-invitation":
            return self.resend_invitation()
        if action == "cancel-invitation":
            return self.cancel_invitation()
        raise Http404("Acao nao encontrada.")

    def add_member(self):
        organization = self.active_membership.organization
        form = TeamMemberAddForm(self.request.POST, organization=organization)
        if not form.is_valid():
            self.add_member_form = form
            return self.render_to_response(self.get_context_data())

        try:
            invitation = send_team_invitation(
                request=self.request,
                organization=organization,
                email=form.cleaned_data["identifier"],
                role=form.cleaned_data["role"],
                invited_by=self.request.user,
            )
        except Exception:
            logger.exception(
                "Falha ao enviar convite da organizacao %s", organization.pk
            )
            messages.error(
                self.request,
                "O convite ficou pendente, mas o e-mail nao pode ser enviado agora. "
                "Tente reenviar.",
            )
            return redirect(self.get_team_url())

        AuditEvent.objects.create(
            actor=self.request.user,
            action="team.invitation_sent",
            target_type="accounts.TeamInvitation",
            target_id=str(invitation.pk),
            metadata={"organization_id": str(organization.pk)},
        )
        messages.success(self.request, "Convite enviado por e-mail com sucesso.")
        return redirect(self.get_team_url())

    def get_target_invitation(self, invitation_id):
        try:
            invitation_id = uuid.UUID(invitation_id)
        except (TypeError, ValueError, AttributeError) as exc:
            raise Http404("Convite nao encontrado.") from exc

        invitation = TeamInvitation.objects.filter(
            id=invitation_id,
            organization=self.active_membership.organization,
            accepted_at__isnull=True,
            revoked_at__isnull=True,
        ).first()
        if invitation is None:
            raise Http404("Convite nao encontrado.")
        return invitation

    def resend_invitation(self):
        invitation = self.get_target_invitation(self.request.POST.get("invitation"))
        try:
            invitation = send_team_invitation(
                request=self.request,
                organization=invitation.organization,
                email=invitation.email,
                role=invitation.role,
                invited_by=self.request.user,
            )
        except Exception:
            logger.exception("Falha ao reenviar convite %s", invitation.pk)
            messages.error(self.request, "Nao foi possivel reenviar o convite agora.")
            return redirect(self.get_team_url())

        AuditEvent.objects.create(
            actor=self.request.user,
            action="team.invitation_resent",
            target_type="accounts.TeamInvitation",
            target_id=str(invitation.pk),
        )
        messages.success(self.request, "Convite reenviado com um novo link seguro.")
        return redirect(self.get_team_url())

    def cancel_invitation(self):
        invitation = self.get_target_invitation(self.request.POST.get("invitation"))
        invitation.revoked_at = timezone.now()
        invitation.save(update_fields=["revoked_at", "updated_at"])
        AuditEvent.objects.create(
            actor=self.request.user,
            action="team.invitation_cancelled",
            target_type="accounts.TeamInvitation",
            target_id=str(invitation.pk),
        )
        messages.success(self.request, "Convite cancelado.")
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
