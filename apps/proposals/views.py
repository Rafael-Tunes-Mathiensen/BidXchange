"""Layouts iniciais do fluxo de propostas."""

from django.urls import reverse

from apps.core.mixins import WorkspaceView


class ProposalListView(WorkspaceView):
    template_name = "workspace/section.html"
    active_section = "proposals"
    page_title = "Propostas"
    page_description = (
        "Compare condições comerciais sem perder o histórico da negociação."
    )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            {
                "eyebrow": "Negociação",
                "primary_label": "Comparar propostas",
                "primary_url_name": "proposals:compare",
                "columns": ("Fornecedor", "Cotação", "Valor", "Prazo de entrega"),
                "rows": (
                    {
                        "cells": (
                            "Têxtil Norte",
                            "Uniformes escolares 2027",
                            "R$ 48.900,00",
                            "25 dias",
                        ),
                        "status": "Menor valor",
                        "tone": "success",
                        "url": reverse(
                            "proposals:detail",
                            kwargs={"proposal_slug": "textil-norte-bx-1042"},
                        ),
                    },
                    {
                        "cells": (
                            "Uniformes Brasil",
                            "Uniformes escolares 2027",
                            "R$ 51.200,00",
                            "18 dias",
                        ),
                        "status": "Menor prazo",
                        "tone": "primary",
                        "url": reverse(
                            "proposals:detail",
                            kwargs={"proposal_slug": "uniformes-brasil-bx-1042"},
                        ),
                    },
                    {
                        "cells": (
                            "Confecções Aurora",
                            "Uniformes escolares 2027",
                            "R$ 52.840,00",
                            "22 dias",
                        ),
                        "status": "Em análise",
                        "tone": "neutral",
                        "url": reverse(
                            "proposals:detail",
                            kwargs={"proposal_slug": "confeccoes-aurora-bx-1042"},
                        ),
                    },
                ),
            }
        )
        return context


class ProposalDetailView(WorkspaceView):
    template_name = "proposals/detail.html"
    active_section = "proposals"
    page_title = "Proposta · Têxtil Norte"
    page_description = "Enviada para Uniformes escolares 2027 em 15 jul. 2026, 09:42."

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            {
                "facts": (
                    ("Valor total", "R$ 48.900,00"),
                    ("Prazo", "25 dias"),
                    ("Pagamento", "30 dias após entrega"),
                    ("Documento fiscal", "Emite NF-e"),
                ),
                "compare_url": reverse("proposals:compare"),
                "message_url": reverse(
                    "chat:thread", kwargs={"thread_slug": "textil-norte"}
                ),
            }
        )
        return context


class ProposalCompareView(WorkspaceView):
    template_name = "proposals/compare.html"
    active_section = "proposals"
    page_title = "Comparar propostas"
    page_description = "Uniformes escolares 2027 · 3 propostas selecionadas."

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["comparison"] = (
            ("Valor total", "R$ 48.900,00", "R$ 51.200,00", "R$ 52.840,00"),
            ("Prazo", "25 dias", "18 dias", "22 dias"),
            ("Pagamento", "30 dias", "20/40 dias", "À vista"),
            ("Avaliação", "4,8 de 5", "4,6 de 5", "4,9 de 5"),
            ("Emite NF-e", "Sim", "Sim", "Sim"),
        )
        return context
