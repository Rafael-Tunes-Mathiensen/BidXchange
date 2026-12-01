"""Consultas agregadas para os relatórios administrativos."""

from django.contrib.auth import get_user_model
from django.db.models import Count, Q
from django.utils import timezone

from accounts.models import Organization
from bidxchange.models import AdministrativeReport, AuditEvent, Proposal, Quote

REPORT_SUBJECTS = (
    ("cotacoes", "Cotações"),
    ("propostas", "Propostas"),
    ("fornecedores", "Fornecedores"),
    ("instituicoes", "Instituições"),
    ("usuarios", "Usuários"),
)
EXPIRED = "VENCIDAS"
ACTIVE_STATES = (("ATIVOS", "Ativos"), ("INATIVOS", "Inativos"))


def report_status_choices(subject):
    if subject == "cotacoes":
        return (*Quote.Status.choices, (EXPIRED, "Vencidas"))
    if subject == "propostas":
        return Proposal.Status.choices
    if subject in ("fornecedores", "instituicoes", "usuarios"):
        return ACTIVE_STATES
    return ()


def _expired_quotes(now):
    return Q(status=Quote.Status.OPEN, closes_at__lte=now)


def _status_filter(subject, status, now):
    if subject == "cotacoes":
        if status == EXPIRED:
            return _expired_quotes(now)
        if status == Quote.Status.OPEN:
            return Q(status=status, closes_at__gt=now)
    if subject in ("cotacoes", "propostas"):
        return Q(status=status)
    return Q(is_active=status == "ATIVOS")


def get_report_counts(*, subject, start, end, status, now):
    """Retorne somente contagens de situações no recorte selecionado."""
    if subject == "cotacoes":
        queryset = Quote.objects.all()
    elif subject == "propostas":
        queryset = Proposal.objects.all()
    elif subject == "usuarios":
        queryset = get_user_model().objects.all()
    else:
        kind = {
            "fornecedores": Organization.Kind.SUPPLIER,
            "instituicoes": Organization.Kind.INSTITUTION,
        }[subject]
        queryset = Organization.objects.filter(kind=kind)

    date_field = "date_joined" if subject == "usuarios" else "created_at"
    if start:
        queryset = queryset.filter(**{f"{date_field}__date__gte": start})
    if end:
        queryset = queryset.filter(**{f"{date_field}__date__lte": end})

    choices = report_status_choices(subject)
    if status:
        choices = tuple((value, label) for value, label in choices if value == status)
    counts = queryset.aggregate(
        **{
            value: Count("pk", filter=_status_filter(subject, value, now))
            for value, _ in choices
        }
    )
    return tuple((label, counts[value]) for value, label in choices)


def list_saved_reports(subject):
    reports = AdministrativeReport.objects.defer("counts")
    return reports.filter(subject=subject) if subject else reports


def get_report_rows():
    now = timezone.now()
    open_quotes = Quote.objects.filter(status=Quote.Status.OPEN)
    quote_counts = open_quotes.aggregate(
        open=Count("pk", filter=Q(closes_at__gt=now)),
        expired=Count("pk", filter=_expired_quotes(now)),
    )
    indicators = (
        ("Organizações ativas", Organization.objects.filter(is_active=True).count()),
        ("Cotações abertas", quote_counts["open"]),
        ("Cotações vencidas ainda abertas", quote_counts["expired"]),
        ("Eventos de auditoria", AuditEvent.objects.count()),
    )
    return tuple({"cells": (label, str(count))} for label, count in indicators)
