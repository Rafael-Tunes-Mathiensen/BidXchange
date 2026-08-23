"""Formatadores compartilhados sem dependencia de dominio."""

from decimal import Decimal


def format_brl(value: Decimal | None) -> str:
    if value is None:
        return "Sem propostas"
    formatted = f"{value:,.2f}"
    return "R$ " + formatted.replace(",", "_").replace(".", ",").replace("_", ".")
