"""Consultas do perfil e das confirmações organizacionais pendentes."""

from django.utils import timezone

from accounts.models import OrganizationEmailVerificationToken


def get_profile_summary(organization):
    if organization is None:
        return {"team_size": 0, "pending_email_verification": None}
    return {
        "team_size": organization.memberships.filter(is_active=True).count(),
        "pending_email_verification": OrganizationEmailVerificationToken.objects.filter(
            organization=organization,
            used_at__isnull=True,
            expires_at__gt=timezone.now(),
        ).first(),
    }
