"""Rotas e controle de acesso dos espaços de trabalho por organização."""

from functools import wraps

from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect
from django.urls import reverse

from accounts.membership import get_active_membership
from accounts.models import Organization

WORKSPACE_NAMESPACES = {
    Organization.Kind.INSTITUTION: "institution",
    Organization.Kind.SUPPLIER: "supplier",
}

SYSTEM_ADMIN_HOME = "core:admin-support"

WORKSPACE_ROUTE_KEYS = (
    "dashboard",
    "quote-list",
    "quote-create",
    "quote-detail",
    "quote-history",
    "quote-update",
    "quote-close",
    "proposal-list",
    "proposal-submit",
    "proposal-detail",
    "proposal-compare",
    "proposal-select",
    "chat-inbox",
    "chat-thread",
    "favorites",
    "favorite-toggle",
    "favorite-remove",
    "ratings",
    "rating-create",
    "votes",
    "poll-create",
    "poll-detail",
    "team",
    "support",
    "notifications",
    "notification-open",
    "notifications-read-all",
    "profile",
    "organization-switch",
    "password-change",
    "password-change-done",
)


def workspace_namespace_for(organization) -> str:
    """Retorne o namespace correspondente ao tipo da organização."""

    return WORKSPACE_NAMESPACES[organization.kind]


def workspace_route_name(organization, route_name: str) -> str:
    """Monte um nome de rota pertencente ao espaço da organização."""

    return f"{workspace_namespace_for(organization)}:{route_name}"


def workspace_reverse(organization, route_name: str, *, kwargs=None) -> str:
    """Resolva uma URL dentro do espaço correto da organização."""

    return reverse(workspace_route_name(organization, route_name), kwargs=kwargs)


def workspace_routes(namespace: str) -> dict[str, str]:
    """Exponha nomes de rota seguros para templates do espaço informado."""

    return {key.replace("-", "_"): f"{namespace}:{key}" for key in WORKSPACE_ROUTE_KEYS}


def workspace_entry_url(request) -> str:
    """Resolva a entrada pós-login, inclusive para contas ainda sem organização."""

    if request.user.is_staff:
        return reverse(SYSTEM_ADMIN_HOME)
    membership = get_active_membership(request)
    if membership is not None:
        return workspace_reverse(membership.organization, "dashboard")
    return reverse("core:workspace-unavailable")


def redirect_to_workspace(request, route_name: str = "dashboard"):
    """Redirecione o usuário para a área de sua organização ativa."""

    if request.user.is_staff:
        return redirect(SYSTEM_ADMIN_HOME)
    membership = get_active_membership(request)
    if membership is None:
        return redirect(workspace_entry_url(request))
    return redirect(workspace_route_name(membership.organization, route_name))


def organization_workspace_required(organization_kind):
    """Proteja uma rota para que somente o tipo de organização esperado a use."""

    def decorator(view_func):
        @wraps(view_func)
        def wrapped(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect_to_login(request.get_full_path())
            # A equipe BidXchange opera somente pela área de administração.
            if request.user.is_staff:
                return redirect(SYSTEM_ADMIN_HOME)
            membership = get_active_membership(request)
            if membership is None or membership.organization.kind != organization_kind:
                raise PermissionDenied
            request.workspace_membership = membership
            request.workspace_organization_kind = organization_kind
            return view_func(request, *args, **kwargs)

        return wrapped

    return decorator
