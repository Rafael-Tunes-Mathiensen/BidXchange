"""Conversas privadas e mensagens da negociacao selecionada."""

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models

from bidxchange.models.base import UUIDTimeStampedModel


class Conversation(UUIDTimeStampedModel):
    proposal = models.OneToOneField(
        "bidxchange.Proposal", on_delete=models.PROTECT, related_name="conversation"
    )
    opened_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="opened_conversations",
    )
    closed_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        db_table = "chat_conversation"
        ordering = ["-created_at"]

    def clean(self) -> None:
        super().clean()
        if self.proposal_id and self.proposal.status != "SELECTED":
            raise ValidationError(
                {"proposal": "A conversa exige uma proposta selecionada."}
            )

    def __str__(self) -> str:
        return f"Conversa da proposta {self.proposal_id}"


class Message(UUIDTimeStampedModel):
    conversation = models.ForeignKey(
        Conversation, on_delete=models.CASCADE, related_name="messages"
    )
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="sent_messages",
    )
    content = models.TextField()
    read_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        db_table = "chat_message"
        ordering = ["created_at"]
        indexes = [models.Index(fields=["conversation", "created_at"])]

    def __str__(self) -> str:
        return f"Mensagem de {self.sender}"
