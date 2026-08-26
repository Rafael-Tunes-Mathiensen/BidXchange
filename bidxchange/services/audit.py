"""Registro centralizado de eventos relevantes para rastreabilidade."""

from __future__ import annotations

from typing import Any

from bidxchange.models import AuditEvent


def record_audit(
    *,
    actor,
    action: str,
    target_type: str,
    target_id: object = "",
    metadata: dict[str, Any] | None = None,
    request=None,
) -> AuditEvent:
    """Registre uma acao de dominio, incluindo o IP quando houver request."""

    ip_address = None
    if request is not None:
        ip_address = request.META.get("REMOTE_ADDR") or None
    return AuditEvent.objects.create(
        actor=actor,
        action=action,
        target_type=target_type,
        target_id=str(target_id) if target_id else "",
        metadata=metadata or {},
        ip_address=ip_address,
    )
