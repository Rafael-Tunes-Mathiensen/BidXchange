"""Páginas públicas, liveness e respostas de erro."""

from django.http import JsonResponse
from django.shortcuts import render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_GET
from django.views.generic import TemplateView


def page_not_found(request, exception=None):
    return render(
        request,
        "accounts/errors/404.html",
        {"requested_path": request.path},
        status=404,
    )


PERMISSION_DENIED_MESSAGE = "Sua conta não tem permissão para concluir esta ação."
CSRF_FAILURE_MESSAGE = (
    "Sua sessão expirou ou o formulário ficou desatualizado. "
    "Recarregue a página ou entre novamente para enviar outra vez."
)


def _wants_json(request):
    return "application/json" in request.headers.get("Accept", "")


def _error_json(code, message):
    return JsonResponse(
        {"ok": False, "error": {"code": code, "message": message}}, status=403
    )


def _safe_referer(request):
    referer = request.headers.get("Referer", "")
    if referer and url_has_allowed_host_and_scheme(
        referer,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return referer
    return ""


def permission_denied(request, exception=None):
    if _wants_json(request):
        return _error_json("permission_denied", PERMISSION_DENIED_MESSAGE)
    return render(request, "accounts/errors/403.html", status=403)


def csrf_failure(request, reason=""):
    """Explique a falha CSRF sem expor a razão técnica recebida do middleware."""
    if _wants_json(request):
        return _error_json("csrf_failed", CSRF_FAILURE_MESSAGE)
    return render(
        request,
        "accounts/errors/csrf.html",
        {
            "retry_url": _safe_referer(request) or reverse("core:workspace-entry"),
            "login_url": reverse("accounts:login"),
        },
        status=403,
    )


def server_error(request):
    return render(request, "accounts/errors/500.html", status=500)


class HomeView(TemplateView):
    template_name = "accounts/home.html"


class PublicSupportView(TemplateView):
    template_name = "accounts/support.html"


class TermsView(TemplateView):
    template_name = "accounts/terms.html"


class PrivacyView(TemplateView):
    template_name = "accounts/privacy.html"


@require_GET
def health_check(request):
    """Exponha somente a liveness do processo."""
    return JsonResponse({"status": "ok"})
