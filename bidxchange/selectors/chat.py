"""Consultas autorizadas de conversas e mensagens."""

from django.db.models import Prefetch

from bidxchange.models import Conversation, Message


def conversations_for(organization):
    return (
        (
            Conversation.objects.filter(proposal__quote__institution=organization)
            | Conversation.objects.filter(proposal__supplier=organization)
        )
        .select_related(
            "proposal__supplier",
            "proposal__quote__institution",
            "proposal__quote",
        )
        .prefetch_related(
            Prefetch(
                "messages",
                queryset=Message.objects.select_related("sender").order_by(
                    "created_at"
                ),
                to_attr="prefetched_messages",
            )
        )
    )


def find_conversation(*, conversations, conversation_id):
    expected_id = str(conversation_id)
    return next(
        (item for item in conversations if str(item.pk) == expected_id),
        None,
    )
