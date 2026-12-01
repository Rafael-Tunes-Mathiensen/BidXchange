"""Salvamento sob demanda dos resultados de relatórios."""

from uuid import uuid4

from django.core import signing
from django.core.exceptions import PermissionDenied, ValidationError

from bidxchange.models import AdministrativeReport
from bidxchange.selectors.reports import REPORT_SUBJECTS, report_status_choices

REPORT_PREVIEW_SALT = "bidxchange.admin-reports.preview"
REPORT_PREVIEW_MAX_AGE = 3600


def sign_report_preview(*, actor, filters, generated_at, counts):
    subject = filters["assunto"]
    status = filters["situacao"]
    start, end = filters["inicio"], filters["fim"]
    return signing.dumps(
        {
            "actor": str(actor.pk),
            "id": str(uuid4()),
            "generated_at": generated_at.isoformat(),
            "subject": subject,
            "subject_label": dict(REPORT_SUBJECTS)[subject],
            "period_start": start.isoformat() if start else None,
            "period_end": end.isoformat() if end else None,
            "status": status,
            "status_label": dict(report_status_choices(subject)).get(status, "Todas"),
            "counts": counts,
        },
        salt=REPORT_PREVIEW_SALT,
    )


def load_report_preview(*, actor, preview_token):
    """Recupere a prévia autenticada sem gravar no histórico."""
    if not actor.is_authenticated or not actor.is_staff:
        raise PermissionDenied

    try:
        snapshot = signing.loads(
            preview_token, salt=REPORT_PREVIEW_SALT, max_age=REPORT_PREVIEW_MAX_AGE
        )
    except signing.BadSignature as exc:
        raise ValidationError("Gere o relatório novamente antes de salvá-lo.") from exc

    if snapshot.pop("actor") != str(actor.pk):
        raise PermissionDenied

    return snapshot


def save_report_preview(*, actor, preview_token):
    snapshot = load_report_preview(actor=actor, preview_token=preview_token)
    report, _ = AdministrativeReport.objects.get_or_create(
        pk=snapshot.pop("id"), defaults=snapshot
    )
    return report
