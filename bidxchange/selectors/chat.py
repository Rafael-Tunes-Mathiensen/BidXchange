"""Consultas autorizadas de conversas e mensagens."""

import base64
import binascii
import json
import uuid

from django.db.models import OuterRef, Q, Subquery
from django.utils.dateparse import parse_datetime

from bidxchange.models import Conversation, Message

CONVERSATION_PAGE_SIZE = 50
MESSAGE_PAGE_SIZE = 50


def cursor_for(item):
    value = json.dumps(
        {"created_at": item.created_at.isoformat(), "pk": str(item.pk)},
        separators=(",", ":"),
    ).encode()
    return base64.urlsafe_b64encode(value).decode().rstrip("=")


def _cursor_values(cursor):
    if not cursor:
        return None
    try:
        padding = "=" * (-len(cursor) % 4)
        value = json.loads(base64.urlsafe_b64decode(cursor + padding))
        created_at = parse_datetime(value["created_at"])
        if created_at is None:
            raise ValueError
        return created_at, str(uuid.UUID(value["pk"]))
    except (
        binascii.Error,
        KeyError,
        TypeError,
        ValueError,
        json.JSONDecodeError,
    ):
        return None


def _after_cursor(queryset, cursor):
    values = _cursor_values(cursor)
    if values is None:
        return queryset
    created_at, pk = values
    return queryset.filter(
        Q(created_at__lt=created_at) | Q(created_at=created_at, pk__lt=pk)
    )


def conversations_for(organization, *, cursor=None, limit=CONVERSATION_PAGE_SIZE):
    latest_message = Message.objects.filter(conversation=OuterRef("pk")).order_by(
        "-created_at", "-pk"
    )
    return (
        _after_cursor(
            Conversation.objects.filter(
                Q(proposal__quote__institution=organization)
                | Q(proposal__supplier=organization)
            )
            .annotate(
                latest_message_content=Subquery(
                    latest_message.values("content")[:1]
                ),
                latest_message_created_at=Subquery(
                    latest_message.values("created_at")[:1]
                ),
            ),
            cursor,
        )
        .select_related(
            "proposal__supplier",
            "proposal__quote__institution",
            "proposal__quote",
        )
        .order_by("-created_at", "-pk")[: limit + 1]
    )


def find_conversation(*, organization, conversation_id):
    return (
        Conversation.objects.filter(
            Q(proposal__quote__institution=organization)
            | Q(proposal__supplier=organization),
            pk=conversation_id,
        )
        .select_related(
            "proposal__supplier",
            "proposal__quote__institution",
            "proposal__quote",
        )
        .first()
    )


def messages_for(conversation, *, cursor=None, limit=MESSAGE_PAGE_SIZE):
    queryset = _after_cursor(
        conversation.messages.select_related("sender").order_by(
            "-created_at", "-pk"
        ),
        cursor,
    )
    return queryset[: limit + 1]
