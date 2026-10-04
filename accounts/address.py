"""Campos e normalização do endereço cadastral brasileiro."""

import re

from django.core.exceptions import ValidationError

ADDRESS_FIELDS = (
    "postal_code",
    "street",
    "number",
    "complement",
    "district",
    "city",
    "state",
)
BRAZIL_STATES = tuple(
    (
        "AC AL AP AM BA CE DF ES GO MA MT MS MG PA PB PR PE PI "
        "RJ RN RS RO RR SC SP SE TO"
    ).split()
)


def normalize_postal_code(value):
    value = value.strip()
    if not re.fullmatch(r"[0-9]{5}-?[0-9]{3}", value):
        raise ValidationError("Informe um CEP com 8 dígitos, como 01001-000.")
    return value.replace("-", "")


def format_address(data):
    """Mantenha o resumo usado nas telas existentes, sem perder os componentes."""
    line = f"{data['street']}, {data['number']}"
    if data.get("complement"):
        line += f", {data['complement']}"
    cep = data["postal_code"]
    return (
        f"{line} — {data['district']}, {data['city']}/{data['state']} "
        f"— CEP {cep[:5]}-{cep[5:]}"
    )
