"""Fachada publica das views do app de contas."""

from .auth_views import (
    EmailConfirmationView,
    EmailVerificationResendView,
    EmailVerificationSentView,
    OrganizationEmailConfirmationView,
    RateLimitedLoginView,
    SecurePasswordResetView,
    SignupChoiceView,
    SignupView,
    TeamInvitationAcceptView,
)

__all__ = [
    "EmailConfirmationView",
    "OrganizationEmailConfirmationView",
    "EmailVerificationResendView",
    "EmailVerificationSentView",
    "RateLimitedLoginView",
    "SecurePasswordResetView",
    "SignupChoiceView",
    "SignupView",
    "TeamInvitationAcceptView",
]
