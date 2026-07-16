"""Painel inicial autenticado."""

from django.urls import reverse

from apps.core.mixins import WorkspaceView


class DashboardView(WorkspaceView):
    template_name = "dashboard/index.html"
    active_section = "dashboard"
    page_title = "Visão geral"
    page_description = "Acompanhe prazos, propostas e decisões da sua organização."

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            {
                "metrics": (
                    {
                        "label": "Cotações abertas",
                        "value": "12",
                        "detail": "3 encerram nesta semana",
                    },
                    {
                        "label": "Propostas recebidas",
                        "value": "38",
                        "detail": "+7 desde ontem",
                    },
                    {
                        "label": "Economia estimada",
                        "value": "14,8%",
                        "detail": "nas negociações concluídas",
                    },
                ),
                "priorities": (
                    {
                        "title": "Revisar propostas de uniformes",
                        "meta": "Encerra hoje às 18:00",
                        "url": reverse("proposals:compare"),
                    },
                    {
                        "title": "Concluir votação de mobiliário",
                        "meta": "2 votos pendentes",
                        "url": reverse("core:votes"),
                    },
                    {
                        "title": "Responder Papelaria Horizonte",
                        "meta": "Nova mensagem há 12 min",
                        "url": reverse("chat:inbox"),
                    },
                ),
                "recent_quotes": (
                    {
                        "title": "Uniformes escolares 2027",
                        "code": "BX-1042",
                        "offers": "11 propostas",
                        "status": "Encerra hoje",
                        "tone": "warning",
                        "url": reverse(
                            "quotes:detail",
                            kwargs={"quote_slug": "uniformes-escolares-2027"},
                        ),
                    },
                    {
                        "title": "Material de laboratório",
                        "code": "BX-1038",
                        "offers": "7 propostas",
                        "status": "2 dias restantes",
                        "tone": "primary",
                        "url": reverse(
                            "quotes:detail",
                            kwargs={"quote_slug": "material-laboratorio"},
                        ),
                    },
                    {
                        "title": "Notebooks administrativos",
                        "code": "BX-1029",
                        "offers": "20 propostas",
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
