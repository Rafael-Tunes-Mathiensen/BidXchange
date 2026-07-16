"""Views públicas da aplicação core."""

from django.http import JsonResponse
from django.views.decorators.http import require_GET
from django.views.generic import TemplateView


class HomeView(TemplateView):
    """Apresente a página inicial do projeto."""

    template_name = "core/home.html"


@require_GET
def health_check(request):
    """Confirme a disponibilidade da aplicação sem expor detalhes internos."""
    return JsonResponse({"status": "ok"})
