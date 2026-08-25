"""Envio atomico de mensagens, notificacoes e auditoria."""

from django.db import transaction

from bidxchange.routing import workspace_reverse
from bidxchange.services import notify_organization, record_audit


@transaction.atomic
def send_message(
    *,
    message,
    conversation,
    sender,
    sender_organization,
    request=None,
):
    message.conversation = conversation
    message.sender = sender
    message.full_clean()
    message.save()
    proposal = conversation.proposal
    recipient_organization = (
        proposal.supplier
        if proposal.quote.institution_id == sender_organization.id
        else proposal.quote.institution
    )
    notify_organization(
        recipient_organization,
        title="Nova mensagem recebida",
        description=(
            f"{sender.full_name or sender.email} enviou uma mensagem sobre "
            f"{proposal.quote.title}."
        ),
        kind="message.sent",
        target_url=workspace_reverse(
            recipient_organization,
            "chat-thread",
            kwargs={"conversation_id": conversation.pk},
        ),
        exclude_user=sender,
    )
    record_audit(
        actor=sender,
        action="message.sent",
        target_type="chat.Conversation",
        target_id=conversation.pk,
        request=request,
    )
    return message
