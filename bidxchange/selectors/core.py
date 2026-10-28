"""Consultas compostas para painel, notificações e relatórios."""

from django.db.models import Count, Q
from django.utils import timezone

from accounts.models import Organization
from bidxchange.models import AuditEvent, Notification, Proposal, Quote, SupportRequest
from bidxchange.policies.quotes import can_create_quote
from bidxchange.presentation import format_proposal_count
from bidxchange.routing import workspace_reverse


def dashboard_data(membership):
    data = {
        "metrics": (),
        "priorities": (),
        "recent_quotes": (),
        "can_create_quote": False,
    }
    if not membership:
        return data
    organization = membership.organization
    if organization.kind == Organization.Kind.INSTITUTION:
        quotes = Quote.objects.filter(institution=organization)
        open_quotes = quotes.filter(
            status=Quote.Status.OPEN,
            closes_at__gt=timezone.now(),
        )
        data["metrics"] = (
            {
                "label": "Cotações abertas",
                "value": str(open_quotes.count()),
                "detail": "recebendo propostas agora",
            },
            {
                "label": "Propostas recebidas",
                "value": str(
                    Proposal.objects.filter(
                        quote__institution=organization,
                        status__in=[
                            Proposal.Status.ACTIVE,
                            Proposal.Status.SELECTED,
                        ],
                    ).count()
                ),
                "detail": "ofertas atuais e selecionadas",
            },
            {
                "label": "Negociações concluídas",
                "value": str(
                    quotes.filter(status=Quote.Status.CLOSED_WITH_WINNER).count()
                ),
                "detail": "com fornecedor escolhido",
            },
        )
        source_quotes = quotes.annotate(
            offer_count=Count(
                "proposals",
                filter=Q(proposals__status=Proposal.Status.ACTIVE),
            )
        ).select_related("category")[:5]
        data["priorities"] = tuple(
            {
                "title": f"Revisar {quote.title}",
                "meta": (
                    f"{format_proposal_count(quote.offer_count)} · encerra "
                    f"{timezone.localtime(quote.closes_at):%d/%m %H:%M}"
                ),
                "url": workspace_reverse(
                    organization, "quote-detail", kwargs={"quote_id": quote.pk}
                ),
            }
            for quote in open_quotes.annotate(
                offer_count=Count(
                    "proposals",
                    filter=Q(proposals__status=Proposal.Status.ACTIVE),
                )
            ).order_by("closes_at")[:4]
        )
        data["can_create_quote"] = can_create_quote(membership)
    else:
        available_quotes = Quote.objects.filter(
            status=Quote.Status.OPEN,
            opens_at__lte=timezone.now(),
            closes_at__gt=timezone.now(),
        )
        own_proposals = Proposal.objects.filter(supplier=organization)
        data["metrics"] = (
            {
                "label": "Oportunidades abertas",
                "value": str(available_quotes.count()),
                "detail": "cotações recebendo propostas",
            },
            {
                "label": "Propostas ativas",
                "value": str(
                    own_proposals.filter(status=Proposal.Status.ACTIVE).count()
                ),
                "detail": "ofertas em avaliação",
            },
            {
                "label": "Propostas selecionadas",
                "value": str(
                    own_proposals.filter(status=Proposal.Status.SELECTED).count()
                ),
                "detail": "negociações conquistadas",
            },
        )
        source_quotes = available_quotes.annotate(
            offer_count=Count(
                "proposals",
                filter=Q(proposals__status=Proposal.Status.ACTIVE),
            )
        ).select_related("category")[:5]
        data["priorities"] = tuple(
            {
                "title": f"Avaliar oportunidade: {quote.title}",
                "meta": (f"Encerra {timezone.localtime(quote.closes_at):%d/%m %H:%M}"),
                "url": workspace_reverse(
                    organization, "quote-detail", kwargs={"quote_id": quote.pk}
                ),
            }
            for quote in available_quotes.order_by("closes_at")[:4]
        )
    data["recent_quotes"] = tuple(
        {
            "title": quote.title,
            "code": quote.code,
            "offers": format_proposal_count(quote.offer_count),
            "status": quote.get_status_display(),
            "tone": "primary" if quote.is_accepting_proposals else "neutral",
            "url": workspace_reverse(
                organization, "quote-detail", kwargs={"quote_id": quote.pk}
            ),
        }
        for quote in source_quotes
    )
    return data


def _notification_scope(*, user, organization=None):
    query = Q(recipient=user)
    if organization is not None:
        query |= Q(organization=organization)
    return query


def list_notifications(*, user, organization=None):
    return Notification.objects.filter(
        _notification_scope(user=user, organization=organization)
    ).distinct()


def count_unread_notifications(*, user, organization=None) -> int:
    return (
        list_notifications(user=user, organization=organization)
        .filter(read_at__isnull=True)
        .count()
    )


def list_support_requests(user):
    return SupportRequest.objects.filter(requester=user)


def list_all_support_requests(*, kind: str = "", pending_only: bool = False):
    """Fila completa de chamados para a equipe BidXchange."""

    queryset = SupportRequest.objects.select_related(
        "requester", "assigned_to", "created_category"
    ).order_by("-created_at", "-pk")
    if kind:
        queryset = queryset.filter(kind=kind)
    if pending_only:
        queryset = queryset.filter(
            kind=SupportRequest.Kind.CATEGORY, category_decision=""
        )
    return queryset


def get_report_rows():
    return (
        {
            "cells": (
                "Organizações ativas",
                str(Organization.objects.filter(is_active=True).count()),
                "Agora",
                "PostgreSQL",
            ),
            "status": "Atualizado",
            "tone": "success",
        },
        {
            "cells": (
                "Cotações abertas",
                str(Quote.objects.filter(status=Quote.Status.OPEN).count()),
                "Agora",
                "PostgreSQL",
            ),
            "status": "Atualizado",
            "tone": "success",
        },
        {
            "cells": (
                "Eventos de auditoria",
                str(AuditEvent.objects.count()),
                "Agora",
                "PostgreSQL",
            ),
            "status": "Atualizado",
            "tone": "success",
        },
    )
