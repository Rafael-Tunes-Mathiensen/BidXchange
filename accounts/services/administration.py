"""Controle administrativo de acesso às contas do produto."""

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone

from accounts.models import User
from accounts.policies import can_manage_accounts
from bidxchange.realtime import revoke_workspace_access
from bidxchange.services.audit import record_audit


@transaction.atomic
def set_account_active(*, actor, user_id, is_active: bool, ip_address=None) -> bool:
    if not can_manage_accounts(actor):
        raise PermissionDenied

    user = User.objects.select_for_update().get(pk=user_id)
    if user.is_staff or user.is_superuser:
        raise PermissionDenied
    if user.is_registration_pending:
        raise ValidationError("Esta conta ainda aguarda confirmação de e-mail.")
    previous_active = user.is_active
    if previous_active == is_active:
        return False

    user.is_active = is_active
    update_fields = ["is_active"]
    if not is_active:
        user.access_revoked_at = timezone.now()
        update_fields.append("access_revoked_at")
        revoke_workspace_access(user_id=user.pk)
    user.save(update_fields=update_fields)
    record_audit(
        actor=actor,
        action="account.activated" if is_active else "account.deactivated",
        target_type="accounts.User",
        target_id=user.pk,
        metadata={"previous_is_active": previous_active, "is_active": is_active},
        ip_address=ip_address,
    )
    return True
