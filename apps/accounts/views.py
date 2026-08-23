"""Fachada publica das views do app de contas."""

from .auth_views import (
    EmailConfirmationView,
    EmailVerificationResendView,
    EmailVerificationSentView,
    OrganizationSwitchView,
    RateLimitedLoginView,
    SecurePasswordResetView,
    SignupChoiceView,
    SignupView,
    TeamInvitationAcceptView,
)
from .profile_views import ProfileView
from .team_views import TeamView

__all__ = [
    "EmailConfirmationView",
    "EmailVerificationResendView",
    "EmailVerificationSentView",
    "OrganizationSwitchView",
    "ProfileView",
    "RateLimitedLoginView",
    "SecurePasswordResetView",
    "SignupChoiceView",
    "SignupView",
    "TeamInvitationAcceptView",
    "TeamView",
]
