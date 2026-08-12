"""Rotas de autenticacao, cadastro e gestao da organizacao."""

from django.contrib.auth import views as auth_views
from django.urls import path, reverse_lazy

from .forms import EmailAuthenticationForm
from .models import Organization
from .views import (
    EmailConfirmationView,
    EmailVerificationResendView,
    EmailVerificationSentView,
    ProfileView,
    SecurePasswordResetView,
    SignupChoiceView,
    SignupView,
    TeamInvitationAcceptView,
    TeamView,
)

app_name = "accounts"

urlpatterns = [
    path(
        "entrar/",
        auth_views.LoginView.as_view(
            template_name="registration/login.html",
            redirect_authenticated_user=True,
            authentication_form=EmailAuthenticationForm,
        ),
        name="login",
    ),
    path(
        "sair/",
        auth_views.LogoutView.as_view(next_page=reverse_lazy("core:home")),
        name="logout",
    ),
    path("cadastro/", SignupChoiceView.as_view(), name="signup"),
    path(
        "cadastro/instituicao/",
        SignupView.as_view(organization_kind=Organization.Kind.INSTITUTION),
        name="signup-institution",
    ),
    path(
        "cadastro/fornecedor/",
        SignupView.as_view(organization_kind=Organization.Kind.SUPPLIER),
        name="signup-supplier",
    ),
    path(
        "confirmar-email/enviado/",
        EmailVerificationSentView.as_view(),
        name="email-verification-sent",
    ),
    path(
        "confirmar-email/reenviar/",
        EmailVerificationResendView.as_view(),
        name="email-verification-resend",
    ),
    path(
        "confirmar-email/<str:token>/",
        EmailConfirmationView.as_view(),
        name="email-confirm",
    ),
    path(
        "convites/<str:token>/",
        TeamInvitationAcceptView.as_view(),
        name="invitation-accept",
    ),
    path(
        "recuperar-senha/",
        SecurePasswordResetView.as_view(),
        name="password-reset",
    ),
    path(
        "recuperar-senha/enviado/",
        auth_views.PasswordResetDoneView.as_view(
            template_name="registration/password_reset_done.html"
        ),
        name="password-reset-done",
    ),
    path(
        "redefinir/<uidb64>/<token>/",
        auth_views.PasswordResetConfirmView.as_view(
            template_name="registration/password_reset_confirm.html",
            success_url=reverse_lazy("accounts:password-reset-complete"),
        ),
        name="password-reset-confirm",
    ),
    path(
        "redefinir/concluido/",
        auth_views.PasswordResetCompleteView.as_view(
            template_name="registration/password_reset_complete.html"
        ),
        name="password-reset-complete",
    ),
    path(
        "seguranca/senha/",
        auth_views.PasswordChangeView.as_view(
            template_name="registration/password_change_form.html",
            success_url=reverse_lazy("accounts:password-change-done"),
        ),
        name="password-change",
    ),
    path(
        "seguranca/senha/alterada/",
        auth_views.PasswordChangeDoneView.as_view(
            template_name="registration/password_change_done.html"
        ),
        name="password-change-done",
    ),
    path("perfil/", ProfileView.as_view(), name="profile"),
    path("equipe/", TeamView.as_view(), name="team"),
]
