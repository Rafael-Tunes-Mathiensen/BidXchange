"""Layout inicial do canal de comunicação privado."""

from django.urls import reverse

from apps.core.mixins import WorkspaceView


class InboxView(WorkspaceView):
    template_name = "chat/inbox.html"
    active_section = "chat"
    page_title = "Mensagens"
    page_description = "Conversas liberadas após a seleção de uma proposta."

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(
            {
                "threads": (
                    {
                        "name": "Papelaria Horizonte",
                        "subject": "Cotação BX-1018",
                        "preview": "Confirmamos a entrega para sexta-feira.",
                        "time": "10:36",
                        "url": reverse(
                            "chat:thread", kwargs={"thread_slug": "papelaria-horizonte"}
                        ),
                        "active": False,
                    },
                    {
                        "name": "Têxtil Norte",
                        "subject": "Cotação BX-1042",
                        "preview": "Podemos ajustar a grade de tamanhos.",
                        "time": "09:58",
                        "url": reverse(
                            "chat:thread", kwargs={"thread_slug": "textil-norte"}
                        ),
                        "active": False,
                    },
                ),
                "selected_thread": None,
            }
        )
        return context


class ThreadView(InboxView):
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["selected_thread"] = {
            "name": "Têxtil Norte",
            "subject": "Cotação BX-1042 · Uniformes escolares 2027",
            "messages": (
                {
                    "author": "Têxtil Norte",
                    "text": (
                        "Bom dia. Podemos ajustar a grade de tamanhos antes "
                        "do fechamento."
                    ),
                    "time": "09:58",
                    "mine": False,
                },
                {
                    "author": "Você",
                    "text": "Bom dia. Enviaremos a distribuição final ainda hoje.",
                    "time": "10:04",
                    "mine": True,
                },
            ),
        }
        return context
