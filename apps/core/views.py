"""Views públicas e páginas transversais do BidXchange."""

from django.db import DatabaseError, connection
from django.http import JsonResponse
from django.urls import reverse
from django.views.decorators.http import require_GET
from django.views.generic import TemplateView

from .mixins import StaffWorkspaceView, WorkspaceView


class HomeView(TemplateView):
    """Apresente a proposta de valor e os acessos principais."""

    template_name = "core/home.html"


class SectionView(WorkspaceView):
    """Renderize seções tabulares simples com uma estrutura comum."""

    template_name = "workspace/section.html"
    eyebrow = "Área de trabalho"
    primary_label = ""
    primary_url_name = ""
    columns = ()
    rows = ()
    empty_message = "Nenhum registro encontrado."

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            {
                "eyebrow": self.eyebrow,
                "primary_label": self.primary_label,
                "primary_url_name": self.primary_url_name,
                "columns": self.columns,
                "rows": self.rows,
                "empty_message": self.empty_message,
            }
        )
        return context


class FavoritesView(SectionView):
    active_section = "favorites"
    page_title = "Fornecedores favoritos"
    page_description = "Acompanhe parceiros recorrentes e acesse seu histórico."
    columns = ("Fornecedor", "Categorias", "Avaliação", "Última negociação")
    rows = (
        {
            "cells": (
                "Papelaria Horizonte",
                "Papelaria e escritório",
                "4,9 de 5",
                "12 jun. 2026",
            ),
            "status": "Verificado",
            "tone": "success",
        },
        {
            "cells": ("TechEdu Soluções", "Tecnologia", "4,7 de 5", "28 mai. 2026"),
            "status": "Verificado",
            "tone": "success",
        },
    )


class RatingsView(SectionView):
    active_section = "ratings"
    page_title = "Avaliações"
    page_description = "Registre e consulte a experiência após cada negociação."
    columns = ("Cotação", "Fornecedor", "Nota", "Situação")
    rows = (
        {
            "cells": (
                "Material de laboratório",
                "LabPrime",
                "—",
                "Aguardando avaliação",
            ),
            "status": "Pendente",
            "tone": "warning",
        },
        {
            "cells": (
                "Notebooks administrativos",
                "TechEdu Soluções",
                "5,0",
                "Avaliada em 28 mai.",
            ),
            "status": "Concluída",
            "tone": "success",
        },
    )


class NotificationsView(SectionView):
    active_section = "notifications"
    page_title = "Notificações"
    page_description = "Atualizações importantes de cotações, propostas e equipe."
    columns = ("Evento", "Origem", "Recebida", "Leitura")
    rows = (
        {
            "cells": (
                "Nova proposta recebida",
                "Cotação #BX-1042",
                "Há 8 minutos",
                "Ainda não lida",
            ),
            "status": "Nova",
            "tone": "primary",
        },
        {
            "cells": (
                "Prazo termina amanhã",
                "Cotação #BX-1038",
                "Hoje, 09:15",
                "Lida",
            ),
            "status": "Prazo",
            "tone": "warning",
        },
    )


class VotesView(SectionView):
    active_section = "votes"
    page_title = "Votações internas"
    page_description = "Centralize a decisão da equipe antes da escolha final."
    columns = ("Cotação", "Participação", "Proposta líder", "Prazo")
    rows = (
        {
            "cells": (
                "Uniformes escolares 2027",
                "6 de 8 membros",
                "Têxtil Norte",
                "Hoje, 18:00",
            ),
            "status": "Em votação",
            "tone": "primary",
        },
        {
            "cells": (
                "Mobiliário da biblioteca",
                "8 de 8 membros",
                "Forma Móveis",
                "Encerrada ontem",
            ),
            "status": "Concluída",
            "tone": "success",
        },
    )


class SupportView(SectionView):
    active_section = "support"
    page_title = "Suporte"
    page_description = "Consulte orientações ou acompanhe solicitações abertas."
    primary_label = "Nova solicitação"
    primary_url_name = "core:support"
    columns = ("Protocolo", "Assunto", "Atualização", "Situação")
    rows = (
        {
            "cells": (
                "#SUP-218",
                "Dúvida sobre encerramento",
                "Hoje, 10:42",
                "Equipe respondeu",
            ),
            "status": "Respondido",
            "tone": "success",
        },
    )


class ReportsView(StaffWorkspaceView):
    template_name = "workspace/section.html"
    active_section = "reports"
    page_title = "Relatórios e auditoria"
    page_description = "Visão administrativa de uso, empresas e negociações."

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            {
                "eyebrow": "Administração",
                "primary_label": "Abrir Django Admin",
                "primary_url": reverse("admin:index"),
                "columns": ("Relatório", "Período", "Atualização", "Disponibilidade"),
                "rows": (
                    {
                        "cells": (
                            "Cotações por categoria",
                            "Últimos 30 dias",
                            "Hoje, 06:00",
                            "Pronto para exportar",
                        ),
                        "status": "Disponível",
                        "tone": "success",
                    },
                    {
                        "cells": (
                            "Empresas pendentes",
                            "Tempo real",
                            "Agora",
                            "3 validações",
                        ),
                        "status": "Atenção",
                        "tone": "warning",
                    },
                ),
            }
        )
        return context


@require_GET
def health_check(request):
    """Confirme que a aplicação e seu banco estão prontos para receber tráfego."""

    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
    except DatabaseError:
        return JsonResponse({"status": "unavailable"}, status=503)

    return JsonResponse({"status": "ok"})
