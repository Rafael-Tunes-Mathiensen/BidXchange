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
    ip_address: str | None = None,
) -> AuditEvent:
    """Registre uma ação de domínio com dados já extraídos da camada HTTP."""

    return AuditEvent.objects.create(
        actor=actor,
        action=action,
        target_type=target_type,
        target_id=str(target_id) if target_id else "",
        metadata=metadata or {},
        ip_address=ip_address,
    )
