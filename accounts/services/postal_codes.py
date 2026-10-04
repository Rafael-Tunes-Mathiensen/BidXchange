"""Consulta limitada ao ViaCEP, sem aceitar destinos fornecidos pelo cliente."""

import json
from urllib.error import URLError
from urllib.request import Request, urlopen

from django.core.cache import cache
from django.core.exceptions import ValidationError

from accounts.address import BRAZIL_STATES, normalize_postal_code


class PostalCodeUnavailable(Exception):
    pass


def lookup_postal_code(value):
    cep = normalize_postal_code(value)
    key = f"postal-code:v1:{cep}"
    cached = cache.get(key)
    if cached is not None:
        return None if cached is False else cached
    request = Request(
        f"https://viacep.com.br/ws/{cep}/json/", headers={"Accept": "application/json"}
    )
    try:
        with urlopen(request, timeout=4) as response:
            payload = json.loads(response.read(16385))
        if not isinstance(payload, dict):
            raise ValueError("Resposta inválida")
        if payload.get("erro"):
            cache.set(key, False, 300)
            return None
        if (
            not isinstance(payload.get("cep"), str)
            or normalize_postal_code(payload["cep"]) != cep
            or payload.get("uf") not in BRAZIL_STATES
        ):
            raise ValueError("Resposta inválida")
        fields = {
            "street": "logradouro",
            "district": "bairro",
            "city": "localidade",
            "state": "uf",
        }
        result = {name: payload.get(source, "") for name, source in fields.items()}
        if (
            not all(isinstance(value, str) for value in result.values())
            or not result["city"]
        ):
            raise ValueError("Resposta inválida")
        limits = {"street": 150, "district": 100, "city": 100, "state": 2}
        if any(len(result[name]) > limit for name, limit in limits.items()):
            raise ValueError("Resposta inválida")
    except (
        URLError,
        TimeoutError,
        OSError,
        ValueError,
        TypeError,
        ValidationError,
    ) as exc:
        raise PostalCodeUnavailable from exc
    cache.set(key, result, 86400)
    return result
