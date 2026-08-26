"""Páginas públicas, liveness e respostas de erro."""

from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET
from django.views.generic import TemplateView


def page_not_found(request, exception=None):
    return render(
        request,
        "accounts/errors/404.html",
        {"requested_path": request.path},
        status=404,
    )


def permission_denied(request, exception=None):
    return render(request, "accounts/errors/403.html", status=403)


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
