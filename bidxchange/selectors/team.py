"""Consultas de convites da organização ativa."""

import uuid

from accounts.models import TeamInvitation


def get_pending_invitation(*, invitation_id, organization):
    try:
        invitation_id = uuid.UUID(str(invitation_id))
    except (TypeError, ValueError, AttributeError) as exc:
        raise TeamInvitation.DoesNotExist from exc
    return TeamInvitation.objects.get(
        id=invitation_id,
        organization=organization,
        accepted_at__isnull=True,
        revoked_at__isnull=True,
    )
