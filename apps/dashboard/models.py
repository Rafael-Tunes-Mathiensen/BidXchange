"""Relatorios gerenciais solicitados pela administracao."""

from django.conf import settings
from django.db import models

from apps.core.models import UUIDTimeStampedModel


class GeneratedReport(UUIDTimeStampedModel):
    class Kind(models.TextChoices):
        QUOTES = "QUOTES", "Cotacoes"
        PROPOSALS = "PROPOSALS", "Propostas"
        SUPPLIERS = "SUPPLIERS", "Fornecedores"
        INSTITUTIONS = "INSTITUTIONS", "Instituicoes"
        USERS = "USERS", "Usuarios"

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pendente"
        READY = "READY", "Disponivel"
        FAILED = "FAILED", "Falhou"

    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="generated_reports",
    )
    kind = models.CharField(max_length=20, choices=Kind)
    filters = models.JSONField(default=dict, blank=True)
    result = models.JSONField(default=dict, blank=True)
    status = models.CharField(max_length=10, choices=Status, default=Status.PENDING)
    generated_at = models.DateTimeField(blank=True, null=True)
    download_url = models.URLField(blank=True)
    error_message = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["requested_by", "status", "created_at"])]

    def __str__(self) -> str:
        return f"{self.get_kind_display()} - {self.created_at:%Y-%m-%d}"
