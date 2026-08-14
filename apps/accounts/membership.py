"""Resolve the organization currently selected for an authenticated request."""

import uuid

from django.http import Http404

ACTIVE_ORGANIZATION_SESSION_KEY = "active_organization_id"


def available_memberships(user):
    """Return active memberships in a deterministic order."""

    return (
        user.organization_memberships.filter(
            is_active=True,
            organization__is_active=True,
        )
        .select_related("organization")
        .order_by("organization__legal_name")
    )


def get_active_membership(
    request,
    *,
    organization_id=None,
    strict=False,
):
    """Resolve and persist the request's active organization membership.

    ``organization_id`` is only accepted when the caller explicitly exposes an
    organization switcher. Other views rely on the validated session value, so
    unrelated form fields cannot silently change the data scope.
    """

    if not request.user.is_authenticated:
        return None

    cached = getattr(request, "_active_organization_membership", None)
    if cached is not None and organization_id is None:
        return cached

    memberships = available_memberships(request.user)
    membership = None

    if organization_id:
        try:
            parsed_id = uuid.UUID(str(organization_id))
        except (TypeError, ValueError, AttributeError) as exc:
            if strict:
                raise Http404("Organizacao nao encontrada.") from exc
        else:
            membership = memberships.filter(organization_id=parsed_id).first()
            if membership is None and strict:
                raise Http404("Organizacao nao encontrada.")
    elif organization_id is not None and strict:
        raise Http404("Organizacao nao encontrada.")

    if membership is None and organization_id is None:
        session_id = request.session.get(ACTIVE_ORGANIZATION_SESSION_KEY)
        if session_id:
            try:
                parsed_session_id = uuid.UUID(str(session_id))
            except (TypeError, ValueError, AttributeError):
                parsed_session_id = None
            if parsed_session_id:
                membership = memberships.filter(
                    organization_id=parsed_session_id
                ).first()

    if membership is None and not (organization_id and strict):
        membership = memberships.first()

    if membership:
        active_id = str(membership.organization_id)
        if request.session.get(ACTIVE_ORGANIZATION_SESSION_KEY) != active_id:
            request.session[ACTIVE_ORGANIZATION_SESSION_KEY] = active_id
        request._active_organization_membership = membership
    else:
        request.session.pop(ACTIVE_ORGANIZATION_SESSION_KEY, None)

    return membership
