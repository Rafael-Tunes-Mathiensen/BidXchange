"""Modelos compartilhados, suporte, notificacoes e auditoria."""

import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q


class UUIDTimeStampedModel(models.Model):
    """Base abstrata com identificador publico e trilha temporal."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class Notification(UUIDTimeStampedModel):
    """Aviso direcionado a um usuario ou a uma organizacao."""

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
        blank=True,
        null=True,
    )
    organization = models.ForeignKey(
        "accounts.Organization",
        on_delete=models.CASCADE,
        related_name="notifications",
        blank=True,
        null=True,
    )
    title = models.CharField(max_length=150)
    description = models.TextField()
    kind = models.CharField(max_length=50)
    target_url = models.CharField(max_length=255, blank=True)
    read_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=Q(recipient__isnull=False) | Q(organization__isnull=False),
                name="core_notification_has_target",
            )
        ]
        indexes = [
            models.Index(fields=["recipient", "read_at"]),
            models.Index(fields=["organization", "read_at"]),
        ]

    def __str__(self) -> str:
        return self.title


class SupportRequest(UUIDTimeStampedModel):
    """Solicitacao de suporte registrada e acompanhada pela administracao."""

    class Status(models.TextChoices):
        OPEN = "OPEN", "Aberta"
        IN_PROGRESS = "IN_PROGRESS", "Em atendimento"
        ANSWERED = "ANSWERED", "Respondida"
        CLOSED = "CLOSED", "Encerrada"

    requester = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="support_requests",
    )
    subject = models.CharField(max_length=150)
    description = models.TextField()
    response_email = models.EmailField()
    attachment_url = models.URLField(blank=True)
    status = models.CharField(max_length=20, choices=Status, default=Status.OPEN)
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="assigned_support_requests",
        blank=True,
        null=True,
    )
    response = models.TextField(blank=True)
    responded_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["status", "created_at"])]

    def __str__(self) -> str:
        return self.subject


class AuditEvent(models.Model):
    """Registro imutavel das acoes relevantes para rastreabilidade."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="audit_events",
        blank=True,
        null=True,
    )
    action = models.CharField(max_length=100)
    target_type = models.CharField(max_length=100)
    target_id = models.CharField(max_length=64, blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    ip_address = models.GenericIPAddressField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True, editable=False)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["action", "created_at"]),
            models.Index(fields=["target_type", "target_id"]),
        ]

    def __str__(self) -> str:
        return f"{self.action} - {self.created_at:%Y-%m-%d %H:%M:%S}"
