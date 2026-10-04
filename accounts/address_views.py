"""HTTP da consulta pública de CEP usada no cadastro."""

from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.http import JsonResponse
from django.views.decorators.http import require_GET

from accounts.address import normalize_postal_code
from accounts.services.postal_codes import PostalCodeUnavailable, lookup_postal_code


@require_GET
def postal_code_lookup(request):
    try:
        cep = normalize_postal_code(request.GET.get("cep", ""))
    except ValidationError:
        return JsonResponse({"message": "Informe um CEP com 8 dígitos."}, status=400)
    # Limita chamadas por cliente, sem usar cabeçalhos de proxy não confiáveis.
    key = f"postal-code-rate:{request.META.get('REMOTE_ADDR', 'unknown')}"
    cache.add(key, 0, 60)
    if cache.incr(key) > 30:
        return JsonResponse(
            {"message": "Aguarde um minuto ou preencha o endereço manualmente."},
            status=429,
        )
    try:
        result = lookup_postal_code(cep)
    except PostalCodeUnavailable:
        return JsonResponse(
            {"message": "Consulta indisponível. Preencha o endereço manualmente."},
            status=503,
        )
    if result is None:
        return JsonResponse(
            {
                "message": (
                    "CEP não encontrado. Confira o CEP ou "
                    "preencha o endereço manualmente."
                )
            },
            status=404,
        )
    return JsonResponse(result)
