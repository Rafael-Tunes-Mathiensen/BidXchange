"""Cadastro, perfil e administração segura da equipe."""

import hashlib
import logging
from urllib.parse import urlencode

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model, login
from django.contrib.auth import views as auth_views
from django.core.cache import cache
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError, transaction
from django.http import HttpResponseRedirect
from django.shortcuts import redirect
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views import View
from django.views.decorators.cache import never_cache
from django.views.generic import FormView, TemplateView

from accounts.services import register_organization
from bidxchange.models import AuditEvent
from bidxchange.routing import (
    redirect_to_workspace,
    workspace_entry_url,
)

from .dtos import LoginAttemptDTO, OrganizationRegistrationDTO
from .emails import digest_token, send_email_verification
from .forms import (
    EmailAuthenticationForm,
    EmailVerificationResendForm,
    InvitationSignupForm,
    OrganizationSignupForm,
)
from .membership import get_active_membership
from .models import (
    EmailVerificationToken,
    Organization,
    OrganizationEmailVerificationToken,
    OrganizationMembership,
    TeamInvitation,
)

logger = logging.getLogger(__name__)


class RateLimitedLoginView(auth_views.LoginView):
    """Throttle repeated authentication failures without disclosing accounts."""

    template_name = "accounts/registration/login.html"
    redirect_authenticated_user = True
    authentication_form = EmailAuthenticationForm

    def get_rate_limit_key(self):
        return LoginAttemptDTO.from_request(self.request).rate_limit_key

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

    def get_success_url(self):
        redirect_url = self.get_redirect_url()
        if redirect_url:
            return redirect_url
        return workspace_entry_url(self.request)


class SignupChoiceView(TemplateView):
    template_name = "accounts/signup_choice.html"


@method_decorator(never_cache, name="dispatch")
class SignupView(FormView):
    """Cadastre uma conta e sua organização em uma única transação."""

    template_name = "accounts/signup_preview.html"
    form_class = OrganizationSignupForm
    success_url = reverse_lazy("accounts:email-verification-sent")
    organization_kind = None

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and get_active_membership(request) is not None:
            return redirect_to_workspace(request)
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
                "organization_type_label": (
                    "instituição de ensino" if is_institution else "empresa fornecedora"
                ),
                "account_label": "Instituição" if is_institution else "Fornecedor",
            }
        )
        return context

    def form_valid(self, form):
        try:
            user = register_organization(
                user=form.save(commit=False),
                organization_kind=self.organization_kind,
                registration=OrganizationRegistrationDTO.from_cleaned_data(
                    form.cleaned_data
                ),
                request=self.request,
            )
        except IntegrityError:
            form.add_error(
                None,
                "Não foi possível concluir o cadastro. Verifique os dados informados.",
            )
            return self.form_invalid(form)

        try:
            send_email_verification(request=self.request, user=user)
        except Exception:
            logger.exception("Falha ao enviar confirmação para %s", user.pk)
            messages.warning(
                self.request,
                "A conta foi criada, mas o e-mail não pode ser enviado agora. "
                "Use a opção de reenvio.",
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
        return super().get_context_data(**kwargs)


class SecurePasswordResetView(auth_views.PasswordResetView):
    """Use o fluxo nativo do Django e limite disparos repetidos por endereço."""

    template_name = "accounts/registration/password_reset_form.html"
    email_template_name = "accounts/emails/password_reset.txt"
    html_email_template_name = "accounts/emails/password_reset.html"
    subject_template_name = "accounts/emails/password_reset_subject.txt"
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
    """Reenvie sem revelar se o endereço corresponde a uma conta pendente."""

    def post(self, request):
        form = EmailVerificationResendForm(request.POST)
        if form.is_valid():
            email = form.cleaned_data["email"]
            user = (
                get_user_model()
                .objects.filter(email__iexact=email, is_active=False)
                .first()
            )
            if user:
                try:
                    send_email_verification(request=request, user=user)
                except Exception:
                    logger.exception("Falha ao reenviar confirmação para %s", user.pk)
        messages.success(
            request,
            "Se houver uma confirmação pendente, enviaremos novas instruções.",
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
            Organization.objects.filter(
                memberships__user=user,
                memberships__role=OrganizationMembership.Role.OWNER,
                memberships__is_active=True,
                email__iexact=user.email,
            ).update(is_verified=True)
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
        messages.success(request, "E-mail confirmado. Sua conta está pronta para uso.")
        return redirect_to_workspace(request)


class OrganizationEmailConfirmationView(TemplateView):
    """Confirme o novo e-mail antes de aplicá-lo à organização."""

    template_name = "accounts/organization_email_confirmation.html"

    def dispatch(self, request, *args, **kwargs):
        self.raw_token = kwargs["token"]
        return super().dispatch(request, *args, **kwargs)

    def get_verification(self, *, lock=False):
        queryset = OrganizationEmailVerificationToken.objects.select_related(
            "organization", "requested_by"
        )
        if lock:
            # ``requested_by`` is optional, therefore ``select_related`` uses an
            # outer join. PostgreSQL cannot lock the nullable side of that join;
            # lock only the verification token row that is being consumed.
            queryset = queryset.select_for_update(of=("self",))
        return queryset.filter(token_hash=digest_token(self.raw_token)).first()

    @staticmethod
    def is_valid(verification):
        return bool(
            verification
            and verification.used_at is None
            and verification.expires_at > timezone.now()
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        verification = kwargs.get("verification") or self.get_verification()
        context.update(
            {
                "verification": verification,
                "verification_valid": self.is_valid(verification),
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
            organization = verification.organization
            organization.email = verification.email
            organization.is_verified = True
            organization.save(update_fields=["email", "is_verified", "updated_at"])
            OrganizationEmailVerificationToken.objects.filter(
                organization=organization,
                used_at__isnull=True,
            ).update(used_at=now)
            AuditEvent.objects.create(
                actor=verification.requested_by,
                action="organization.email_verified",
                target_type="accounts.Organization",
                target_id=str(organization.pk),
                metadata={"email": organization.email},
            )

        messages.success(request, "O novo e-mail da organização foi confirmado.")
        if request.user.is_authenticated:
            return redirect_to_workspace(request)
        return redirect("core:home")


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
        messages.success(request, f"Você agora faz parte de {invitation.organization}.")
        return redirect_to_workspace(request)
