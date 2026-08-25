"""Rotas WebSocket do app autenticado."""

from django.urls import path

from bidxchange.consumers import WorkspaceConsumer

websocket_urlpatterns = [
    path("ws/atualizacoes/", WorkspaceConsumer.as_asgi()),
]
