"""Layouts iniciais do fluxo de cotações."""

from django.urls import reverse

from apps.core.mixins import WorkspaceView


class QuoteListView(WorkspaceView):
    template_name = "workspace/section.html"
    active_section = "quotes"
    page_title = "Cotações"
    page_description = (
        "Publique necessidades e acompanhe a concorrência em um só lugar."
    )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            {
                "eyebrow": "Compras",
                "primary_label": "Nova cotação",
                "primary_url_name": "quotes:create",
                "columns": ("Cotação", "Categoria", "Encerramento", "Melhor oferta"),
                "rows": (
                    {
                        "cells": (
                            "Uniformes escolares 2027",
                            "Vestuário",
                            "Hoje, 18:00",
                            "R$ 48.900,00",
                        ),
                        "status": "Aberta",
                        "tone": "primary",
                        "url": reverse(
                            "quotes:detail",
                            kwargs={"quote_slug": "uniformes-escolares-2027"},
                        ),
                    },
                    {
                        "cells": (
                            "Material de laboratório",
                            "Laboratório",
                            "17 jul. 2026",
                            "R$ 16.420,00",
                        ),
                        "status": "Aberta",
                        "tone": "primary",
                        "url": reverse(
                            "quotes:detail",
                            kwargs={"quote_slug": "material-laboratorio"},
                        ),
                    },
                    {
                        "cells": (
                            "Notebooks administrativos",
                            "Tecnologia",
                            "28 mai. 2026",
                            "R$ 84.150,00",
                        ),
                        "status": "Concluída",
                        "tone": "success",
                        "url": reverse(
                            "quotes:detail",
                            kwargs={"quote_slug": "notebooks-administrativos"},
                        ),
                    },
                ),
            }
        )
        return context


class QuoteCreateView(WorkspaceView):
    template_name = "quotes/form.html"
    active_section = "quotes"
    page_title = "Nova cotação"
    page_description = "Defina escopo, prazo e condições com informações objetivas."


class QuoteDetailView(WorkspaceView):
    template_name = "quotes/detail.html"
    active_section = "quotes"
    page_title = "Uniformes escolares 2027"
    page_description = "Cotação BX-1042 · aberta até 15 jul. 2026, 18:00."

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            {
                "quote_slug": self.kwargs["quote_slug"],
                "facts": (
                    ("Categoria", "Vestuário"),
                    ("Entrega desejada", "30 ago. 2026"),
                    ("Propostas", "11 recebidas"),
                    ("Melhor valor", "R$ 48.900,00"),
                ),
                "items": (
                    ("Camiseta escolar", "1.200 un.", "Algodão, grade 6 a 16"),
                    ("Calça de uniforme", "800 un.", "Helanca, azul-marinho"),
                    ("Agasalho", "400 un.", "Com bordado institucional"),
                ),
                "compare_url": reverse("proposals:compare"),
            }
        )
        return context
