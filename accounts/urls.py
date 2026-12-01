"""Rotas de autenticação, cadastro e gestão da organização."""

from django.contrib.auth import views as auth_views
from django.urls import path, reverse_lazy

from .address_views import postal_code_lookup
from .models import Organization
from .views import (
    EmailConfirmationView,
    EmailVerificationResendView,
    EmailVerificationSentView,
    OrganizationEmailConfirmationView,
    RateLimitedLoginView,
    SecurePasswordResetView,
    SignupChoiceView,
    SignupView,
    SupplierInvitationAcceptView,
    TeamInvitationAcceptView,
)

app_name = "accounts"

urlpatterns = [
    path("endereco/cep/", postal_code_lookup, name="postal-code-lookup"),
    path(
        "entrar/",
        RateLimitedLoginView.as_view(),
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
        "confirmar-email-organizacao/<str:token>/",
        OrganizationEmailConfirmationView.as_view(),
        name="organization-email-confirm",
    ),
    path(
        "convites/fornecedor/<str:token>/",
        SupplierInvitationAcceptView.as_view(),
        name="supplier-invitation-accept",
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
            template_name="accounts/registration/password_reset_done.html"
        ),
        name="password-reset-done",
    ),
    path(
        "redefinir/<uidb64>/<token>/",
        auth_views.PasswordResetConfirmView.as_view(
            template_name="accounts/registration/password_reset_confirm.html",
            success_url=reverse_lazy("accounts:password-reset-complete"),
        ),
        name="password-reset-confirm",
    ),
    path(
        "redefinir/concluido/",
        auth_views.PasswordResetCompleteView.as_view(
            template_name="accounts/registration/password_reset_complete.html"
        ),
        name="password-reset-complete",
    ),
]
