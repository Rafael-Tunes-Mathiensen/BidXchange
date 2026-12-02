"""Cadastro, perfil e administração segura da equipe."""

import logging
from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth import views as auth_views
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError
from django.http import HttpResponseRedirect, JsonResponse
from django.shortcuts import redirect
from django.urls import reverse, reverse_lazy
from django.utils.decorators import method_decorator
from django.views import View
from django.views.decorators.cache import never_cache
from django.views.generic import FormView, TemplateView

from accounts.services import authentication as authentication_service
from accounts.services import invitations as invitation_service
from accounts.services import supplier_invitations as supplier_invitation_service
from accounts.services import verification as verification_service
from accounts.services.registration import register_organization
from bidxchange.routing import (
    redirect_to_workspace,
    workspace_entry_url,
)

from .dtos import LoginAttemptDTO, OrganizationRegistrationDTO
from .forms import (
    EmailAuthenticationForm,
    EmailVerificationResendForm,
    InvitationSignupForm,
    OrganizationSignupForm,
    OutboxPasswordResetForm,
)
from .membership import get_active_membership
from .models import (
    Organization,
)

logger = logging.getLogger(__name__)

SUPPLIER_INVITATION_SESSION_KEY = "supplier_invitation_token"


class RateLimitedLoginView(auth_views.LoginView):
    """Throttle repeated authentication failures without disclosing accounts."""

    template_name = "accounts/registration/login.html"
    redirect_authenticated_user = True
    authentication_form = EmailAuthenticationForm

    def get_login_attempt(self):
        return LoginAttemptDTO.from_request(self.request)

    def dispatch(self, request, *args, **kwargs):
        if request.method == "POST":
            if authentication_service.consume_login_attempt(self.get_login_attempt()):
                self.rate_limited = True
                form = self.get_form()
                # Não autentique credenciais quando a reserva foi negada.
                form.data = form.data.copy()
                form.data["password"] = ""
                form.add_error(
                    None,
                    "Muitas tentativas. Aguarde alguns minutos e tente novamente.",
                )
                return self.form_invalid(form)
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        authentication_service.clear_login_failures(self.get_login_attempt())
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

    def get_supplier_invitation_token(self):
        if self.organization_kind != Organization.Kind.SUPPLIER:
            return None
        return self.request.session.get(SUPPLIER_INVITATION_SESSION_KEY)

    def get_supplier_invitation(self):
        if not hasattr(self, "_supplier_invitation"):
            invitation = supplier_invitation_service.get_supplier_invitation(
                self.get_supplier_invitation_token()
            )
            status = supplier_invitation_service.supplier_invitation_status(invitation)
            self._supplier_invitation = (
                invitation if status == supplier_invitation_service.VALID else None
            )
        return self._supplier_invitation

    def get_initial(self):
        initial = super().get_initial()
        invitation = self.get_supplier_invitation()
        if invitation is not None:
            initial["email"] = invitation.email
        return initial

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        is_institution = self.organization_kind == Organization.Kind.INSTITUTION
        context.update(
            {
                "organization_type_label": (
                    "instituição de ensino" if is_institution else "empresa fornecedora"
                ),
                "account_label": "Instituição" if is_institution else "Fornecedor",
                "supplier_invitation": self.get_supplier_invitation(),
            }
        )
        return context

    def expects_json(self):
        """Identifique o envio assíncrono sem alterar o fallback HTML."""

        return self.request.headers.get("X-Requested-With") == "XMLHttpRequest"

    def form_invalid(self, form):
        if form.has_error(
            "email",
            OrganizationSignupForm.PENDING_EMAIL_ERROR_CODE,
        ):
            messages.warning(
                self.request,
                OrganizationSignupForm.PENDING_EMAIL_MESSAGE,
            )
            redirect_url = reverse("accounts:email-verification-sent")
            if self.expects_json():
                return JsonResponse({"redirect_url": redirect_url})
            return redirect(redirect_url)

        if self.expects_json():
            return JsonResponse(
                {
                    "errors": {
                        field: [str(error) for error in errors]
                        for field, errors in form.errors.items()
                        if field != "__all__"
                    },
                    "non_field_errors": [
                        str(error) for error in form.non_field_errors()
                    ],
                },
                status=422,
            )
        return super().form_invalid(form)

    def form_valid(self, form):
        try:
            user = register_organization(
                user_data=form.cleaned_data,
                organization_kind=self.organization_kind,
                registration=OrganizationRegistrationDTO.from_cleaned_data(
                    form.cleaned_data
                ),
                ip_address=self.request.META.get("REMOTE_ADDR") or None,
                supplier_invitation_token=self.get_supplier_invitation_token(),
            )
        except IntegrityError:
            form.add_error(
                None,
                "Não foi possível concluir o cadastro. Verifique os dados informados.",
            )
            return self.form_invalid(form)

        self.request.session.pop(SUPPLIER_INVITATION_SESSION_KEY, None)
        try:
            verification_service.send_account_email_verification(
                user=user,
                site_origin=self.request.build_absolute_uri("/"),
            )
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
        if self.expects_json():
            return JsonResponse(
                {"redirect_url": str(self.get_success_url())},
                status=201,
            )
        return super().form_valid(form)


class EmailVerificationSentView(TemplateView):
    template_name = "accounts/email_verification_sent.html"

    def get_context_data(self, **kwargs):
        return super().get_context_data(**kwargs)


class SecurePasswordResetView(auth_views.PasswordResetView):
    """Use o fluxo nativo do Django e limite disparos repetidos por endereço."""

    form_class = OutboxPasswordResetForm
    template_name = "accounts/registration/password_reset_form.html"
    email_template_name = "accounts/emails/password_reset.txt"
    html_email_template_name = "accounts/emails/password_reset.html"
    subject_template_name = "accounts/emails/password_reset_subject.txt"
    success_url = reverse_lazy("accounts:password-reset-done")

    def form_valid(self, form):
        email = form.cleaned_data["email"]
        if authentication_service.consume_password_reset_attempt(email):
            return HttpResponseRedirect(self.get_success_url())
        return super().form_valid(form)


class EmailVerificationResendView(View):
    """Reenvie sem revelar se o endereço corresponde a uma conta pendente."""

    def post(self, request):
        form = EmailVerificationResendForm(request.POST)
        if form.is_valid():
            email = form.cleaned_data["email"]
            user = verification_service.find_pending_user_by_email(email)
            if user:
                try:
                    verification_service.send_account_email_verification(
                        user=user,
                        site_origin=request.build_absolute_uri("/"),
                    )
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
        return verification_service.get_account_email_verification(
            self.raw_token,
            lock=lock,
        )

    @staticmethod
    def is_valid(verification):
        return verification_service.account_email_verification_is_valid(verification)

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
        user = verification_service.confirm_account_email(
            raw_token=self.raw_token,
            ip_address=request.META.get("REMOTE_ADDR") or None,
        )
        if user is None:
            verification = self.get_verification()
            return self.render_to_response(
                self.get_context_data(verification=verification), status=400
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
        return verification_service.get_organization_email_verification(
            self.raw_token,
            lock=lock,
        )

    @staticmethod
    def is_valid(verification):
        return verification_service.organization_email_verification_is_valid(
            verification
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
        organization = verification_service.confirm_organization_email(
            raw_token=self.raw_token,
            ip_address=request.META.get("REMOTE_ADDR") or None,
        )
        if organization is None:
            verification = self.get_verification()
            return self.render_to_response(
                self.get_context_data(verification=verification), status=400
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
        return invitation_service.get_team_invitation(self.raw_token, lock=lock)

    @staticmethod
    def is_valid(invitation):
        return invitation_service.team_invitation_is_valid(invitation)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        invitation = kwargs.get("invitation") or self.get_invitation()
        invitation_valid = self.is_valid(invitation)
        existing_user = None
        if invitation_valid:
            existing_user = invitation_service.find_user_by_email(invitation.email)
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

        existing_user = invitation_service.find_user_by_email(invitation.email)
        if existing_user and not existing_user.is_active:
            if not existing_user.is_registration_pending:
                return self.render_to_response(
                    self.get_context_data(invitation=invitation), status=403
                )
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

        acceptance = invitation_service.accept_team_invitation(
            raw_token=self.raw_token,
            authenticated_user=request.user if request.user.is_authenticated else None,
            new_user_data=form.cleaned_data if form is not None else None,
            ip_address=request.META.get("REMOTE_ADDR") or None,
        )
        if acceptance is None:
            invitation = self.get_invitation()
            return self.render_to_response(
                self.get_context_data(invitation=invitation), status=400
            )

        if acceptance.created_user:
            login(request, acceptance.user)
        messages.success(
            request,
            f"Você agora faz parte de {acceptance.invitation.organization}.",
        )
        return redirect_to_workspace(request)


@method_decorator(never_cache, name="dispatch")
class SupplierInvitationAcceptView(TemplateView):
    """Valide o link e leve o fornecedor ao cadastro com o e-mail preenchido."""

    template_name = "accounts/supplier_invitation_invalid.html"
    status_codes = {
        supplier_invitation_service.INVALID: 404,
        supplier_invitation_service.EXPIRED: 410,
        supplier_invitation_service.USED: 410,
    }

    def get(self, request, *args, **kwargs):
        raw_token = kwargs["token"]
        invitation = supplier_invitation_service.get_supplier_invitation(raw_token)
        status = supplier_invitation_service.supplier_invitation_status(invitation)
        if status != supplier_invitation_service.VALID:
            request.session.pop(SUPPLIER_INVITATION_SESSION_KEY, None)
            return self.render_to_response(
                self.get_context_data(invitation_status=status),
                status=self.status_codes[status],
            )
        request.session[SUPPLIER_INVITATION_SESSION_KEY] = raw_token
        return redirect("accounts:signup-supplier")
