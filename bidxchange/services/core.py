"""Consultas e workflows das áreas gerais do espaço autenticado."""

from __future__ import annotations

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone
from django.utils.text import slugify

from accounts.emails import send_templated_email
from bidxchange.models import (
    Category,
    SupportRequest,
    SupportRequestAttachment,
    normalize_multiline,
)
from bidxchange.selectors.core import list_notifications
from bidxchange.services.audit import record_audit


def mark_all_notifications_read(*, user, organization=None) -> int:
    return (
        list_notifications(user=user, organization=organization)
        .filter(
            read_at__isnull=True,
        )
        .update(read_at=timezone.now())
    )


def open_notification(*, notification_id, user, organization=None):
    notification = list_notifications(user=user, organization=organization).get(
        pk=notification_id,
    )
    if notification.read_at is None:
        notification.read_at = timezone.now()
        notification.save(update_fields=["read_at", "updated_at"])
    return notification


@transaction.atomic
def create_support_request(
    *, requester, validated_data: dict, ip_address: str | None = None
):
    support_request = SupportRequest.objects.create(
        requester=requester,
        subject=validated_data["subject"],
        description=validated_data["description"],
        response_email=validated_data["response_email"],
        kind=validated_data.get("kind") or SupportRequest.Kind.GENERAL,
        requested_category_name=validated_data.get("requested_category_name", ""),
        requested_category_products=validated_data.get(
            "requested_category_products", ""
        ),
    )
    attachment = validated_data.get("attachment")
    if attachment:
        SupportRequestAttachment.objects.create(
            support_request=support_request, **attachment
        )
    record_audit(
        actor=requester,
        action="support.requested",
        target_type="core.SupportRequest",
        target_id=support_request.pk,
        ip_address=ip_address,
        metadata={"has_attachment": bool(attachment)},
    )
    return support_request


CATEGORY_DECISION_HEADINGS = {
    SupportRequest.CategoryDecision.APPROVED: "Pedido de categoria aprovado",
    SupportRequest.CategoryDecision.APPROVED_WITH_CHANGES: (
        "Pedido de categoria aprovado com ajustes"
    ),
    SupportRequest.CategoryDecision.REJECTED: "Pedido de categoria recusado",
}


def _unique_category_slug(name: str) -> str:
    base = slugify(name)[:110] or "categoria"
    slug, suffix = base, 2
    while Category.objects.filter(slug=slug).exists():
        slug = f"{base}-{suffix}"
        suffix += 1
    return slug


@transaction.atomic
def review_category_request(
    *,
    support_request_id,
    reviewer,
    approve: bool,
    name: str = "",
    products: str = "",
    reason: str = "",
    ip_address: str | None = None,
):
    """Aprove (criando a categoria) ou recuse um pedido e avise o fornecedor.

    O e-mail entra na fila na mesma transação da decisão.
    """

    if not reviewer.is_staff:
        raise PermissionDenied
    support_request = (
        SupportRequest.objects.select_for_update()
        .select_related("requester")
        .get(pk=support_request_id, kind=SupportRequest.Kind.CATEGORY)
    )
    if support_request.category_decision:
        raise ValidationError("Este pedido de categoria já foi analisado.")

    decision = SupportRequest.CategoryDecision
    if approve:
        name = name.strip()
        products = normalize_multiline(products)
        if not name:
            raise ValidationError("Informe o nome da categoria.")
        if Category.objects.filter(name__iexact=name).exists():
            raise ValidationError(f"A categoria “{name}” já existe.")
        edited = (
            name != support_request.requested_category_name.strip()
            or products
            != normalize_multiline(support_request.requested_category_products)
        )
        try:
            # Savepoint: uma corrida por nome/slug não pode invalidar a transação.
            with transaction.atomic():
                category = Category.objects.create(
                    name=name,
                    slug=_unique_category_slug(name),
                    description=products,
                )
        except IntegrityError as exc:
            raise ValidationError(f"A categoria “{name}” já existe.") from exc
        support_request.created_category = category
        support_request.category_decision = (
            decision.APPROVED_WITH_CHANGES if edited else decision.APPROVED
        )
    else:
        reason = reason.strip()
        if not reason:
            raise ValidationError("Explique ao fornecedor o motivo da recusa.")
        category = None
        support_request.category_decision = decision.REJECTED

    support_request.status = SupportRequest.Status.ANSWERED
    support_request.response = reason or support_request.get_category_decision_display()
    support_request.responded_at = timezone.now()
    support_request.assigned_to = reviewer
    support_request.save(
        update_fields=[
            "category_decision",
            "created_category",
            "status",
            "response",
            "responded_at",
            "assigned_to",
            "updated_at",
        ]
    )
    record_audit(
        actor=reviewer,
        action="support.category_reviewed",
        target_type="core.SupportRequest",
        target_id=support_request.pk,
        metadata={
            "decision": support_request.category_decision,
            "category_id": str(category.pk) if category else "",
        },
        ip_address=ip_address,
    )
    send_templated_email(
        subject=(
            f"{CATEGORY_DECISION_HEADINGS[support_request.category_decision]}"
            " | BidXchange"
        ),
        recipient=support_request.response_email,
        template_name="category_request_decision",
        context={
            "support_request": support_request,
            "requester": support_request.requester,
            "category": category,
            "reason": reason,
            "heading": CATEGORY_DECISION_HEADINGS[support_request.category_decision],
        },
    )
    return support_request


@transaction.atomic
def answer_support_request(
    *,
    support_request_id,
    responder,
    response: str,
    close: bool = False,
    ip_address: str | None = None,
):
    """Registre a resposta da equipe a um chamado geral e envie-a por e-mail."""

    if not responder.is_staff:
        raise PermissionDenied
    support_request = (
        SupportRequest.objects.select_for_update()
        .select_related("requester")
        .get(pk=support_request_id, kind=SupportRequest.Kind.GENERAL)
    )
    if support_request.status == SupportRequest.Status.CLOSED:
        raise ValidationError("Este chamado já foi encerrado.")
    response = response.strip()
    if not response:
        raise ValidationError("Escreva a resposta ao solicitante.")

    support_request.response = response
    support_request.responded_at = timezone.now()
    support_request.assigned_to = responder
    support_request.status = (
        SupportRequest.Status.CLOSED if close else SupportRequest.Status.ANSWERED
    )
    support_request.save(
        update_fields=[
            "response",
            "responded_at",
            "assigned_to",
            "status",
            "updated_at",
        ]
    )
    record_audit(
        actor=responder,
        action="support.answered",
        target_type="core.SupportRequest",
        target_id=support_request.pk,
        metadata={"status": support_request.status},
        ip_address=ip_address,
    )
    send_templated_email(
        subject=f"Resposta ao chamado “{support_request.subject}” | BidXchange",
        recipient=support_request.response_email,
        template_name="support_request_answer",
        context={
            "support_request": support_request,
            "requester": support_request.requester,
        },
    )
    return support_request
