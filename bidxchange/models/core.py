"""Modelos compartilhados, suporte, notificações e auditoria."""

import uuid

from django.conf import settings
from django.db import models
from django.db.models import Q

from bidxchange.models.base import UUIDTimeStampedModel


class Notification(UUIDTimeStampedModel):
    """Aviso direcionado a um usuário ou a uma organização."""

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
        db_table = "core_notification"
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


def normalize_multiline(value: str) -> str:
    """Padronize quebras de linha vindas de textareas e remova bordas vazias."""

    return "\n".join(line.rstrip() for line in (value or "").splitlines()).strip()


class SupportRequest(UUIDTimeStampedModel):
    """Solicitação de suporte registrada e acompanhada pela administração."""

    class Status(models.TextChoices):
        OPEN = "OPEN", "Aberta"
        IN_PROGRESS = "IN_PROGRESS", "Em atendimento"
        ANSWERED = "ANSWERED", "Respondida"
        CLOSED = "CLOSED", "Encerrada"

    class Kind(models.TextChoices):
        GENERAL = "GENERAL", "Suporte geral"
        CATEGORY = "CATEGORY", "Adicionar Categoria"

    class CategoryDecision(models.TextChoices):
        APPROVED = "APPROVED", "Aprovada"
        APPROVED_WITH_CHANGES = "APPROVED_WITH_CHANGES", "Editada e aprovada"
        REJECTED = "REJECTED", "Recusada"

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
    kind = models.CharField(max_length=20, choices=Kind, default=Kind.GENERAL)
    # Dados propostos pelo fornecedor em pedidos de nova categoria.
    requested_category_name = models.CharField(max_length=100, blank=True)
    requested_category_products = models.TextField(blank=True)
    category_decision = models.CharField(
        max_length=30, choices=CategoryDecision, blank=True
    )
    created_category = models.ForeignKey(
        "bidxchange.Category",
        on_delete=models.SET_NULL,
        related_name="support_requests",
        blank=True,
        null=True,
    )

    @property
    def is_pending_category_review(self) -> bool:
        return self.kind == self.Kind.CATEGORY and not self.category_decision

    class Meta:
        db_table = "core_supportrequest"
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["status", "created_at"])]

    def __str__(self) -> str:
        return self.subject


class SupportRequestAttachment(UUIDTimeStampedModel):
    """Arquivo opcional de um chamado, guardado no banco e servido com permissão.

    O conteúdo fica fora de ``MEDIA_ROOT`` para não depender de armazenamento
    público nem de disco persistente no deploy.
    """

    support_request = models.OneToOneField(
        SupportRequest,
        on_delete=models.CASCADE,
        related_name="attachment",
    )
    file_name = models.CharField(max_length=150)
    content_type = models.CharField(max_length=100)
    size = models.PositiveIntegerField()
    content = models.BinaryField()

    class Meta:
        db_table = "core_supportrequestattachment"

    def __str__(self) -> str:
        return self.file_name


class AuditEvent(models.Model):
    """Registro imutável das ações relevantes para rastreabilidade."""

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
        db_table = "core_auditevent"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["action", "created_at"]),
            models.Index(fields=["target_type", "target_id"]),
        ]

    def __str__(self) -> str:
        return f"{self.action} - {self.created_at:%Y-%m-%d %H:%M:%S}"
