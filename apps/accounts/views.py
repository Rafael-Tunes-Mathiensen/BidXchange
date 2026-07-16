"""Layouts de cadastro, perfil e equipe."""

from django.views.generic import TemplateView

from apps.core.mixins import WorkspaceView


class SignupChoiceView(TemplateView):
    template_name = "accounts/signup_choice.html"


class SignupPreviewView(TemplateView):
    """Apresente o formulário previsto sem persistir um domínio ainda inexistente."""

    template_name = "accounts/signup_preview.html"


class ProfileView(WorkspaceView):
    template_name = "accounts/profile.html"
    active_section = "profile"
    page_title = "Perfil da organização"
    page_description = "Dados cadastrais, preferências e segurança da conta."


class TeamView(WorkspaceView):
    template_name = "workspace/section.html"
    active_section = "team"
    page_title = "Equipe e permissões"
    page_description = "Organize solicitantes e aprovadores com acesso individual."

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            {
                "eyebrow": "Organização",
                "primary_label": "Convidar membro",
                "primary_url_name": "accounts:team",
                "columns": ("Membro", "E-mail", "Perfil", "Último acesso"),
                "rows": (
                    {
                        "cells": (
                            "Ana Martins",
                            "ana@colegioexemplo.edu.br",
                            "Aprovadora",
                            "Hoje, 08:12",
                        ),
                        "status": "Ativa",
                        "tone": "success",
                    },
                    {
                        "cells": (
                            "Carlos Nunes",
                            "carlos@colegioexemplo.edu.br",
                            "Solicitante",
                            "Ontem, 16:40",
                        ),
                        "status": "Ativo",
                        "tone": "success",
                    },
                ),
            }
        )
        return context
