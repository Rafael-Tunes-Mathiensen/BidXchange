"""Formatadores compartilhados sem dependência de domínio."""

from decimal import Decimal


def format_brl(value: Decimal | None) -> str:
    if value is None:
        return "Sem propostas"
    formatted = f"{value:,.2f}"
    return "R$ " + formatted.replace(",", "_").replace(".", ",").replace("_", ".")


def format_proposal_count(value: int) -> str:
    noun = "proposta" if value == 1 else "propostas"
    return f"{value} {noun}"
