"""Apresentação consistente dos dados de cotações."""

from decimal import Decimal

UNIT_LABELS = {
    "unidade": ("unidade", "unidades"),
    "unidades": ("unidade", "unidades"),
    "caixa": ("caixa", "caixas"),
    "caixas": ("caixa", "caixas"),
    "pacote": ("pacote", "pacotes"),
    "pacotes": ("pacote", "pacotes"),
    "kit": ("kit", "kits"),
    "kits": ("kit", "kits"),
    "par": ("par", "pares"),
    "pares": ("par", "pares"),
    "metro": ("metro", "metros"),
    "metros": ("metro", "metros"),
    "metros quadrados": ("metro quadrado", "metros quadrados"),
    "metros cúbicos": ("metro cúbico", "metros cúbicos"),
    "quilograma": ("quilograma", "quilogramas"),
    "quilogramas": ("quilograma", "quilogramas"),
    "grama": ("grama", "gramas"),
    "gramas": ("grama", "gramas"),
    "litro": ("litro", "litros"),
    "litros": ("litro", "litros"),
    "mililitro": ("mililitro", "mililitros"),
    "mililitros": ("mililitro", "mililitros"),
    "hora": ("hora", "horas"),
    "horas": ("hora", "horas"),
    "diária": ("diária", "diárias"),
    "diárias": ("diária", "diárias"),
    "mês": ("mês", "meses"),
    "meses": ("mês", "meses"),
    "licença": ("licença", "licenças"),
    "licenças": ("licença", "licenças"),
}


def format_quantity(value: Decimal, unit: str) -> str:
    """Remova zeros apenas decorativos e aplique a unidade selecionada."""

    number = format(value.normalize(), "f").replace(".", ",")
    singular, plural = UNIT_LABELS.get(unit.casefold(), (unit, unit))
    unit_label = singular if value == 1 else plural
    return f"{number} {unit_label}".strip()
