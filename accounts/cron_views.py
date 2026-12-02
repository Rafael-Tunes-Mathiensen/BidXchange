"""Entrada autenticada para manutenção agendada pela Vercel."""

import os
import secrets

from django.http import HttpResponse, HttpResponseNotAllowed

from accounts.services.cleanup import delete_expired_pending_accounts
from accounts.services.outbox import deliver_pending_emails, purge_finished_emails
from bidxchange.services.quotes import close_expired_quotes


def _unauthorized_or_not_allowed(request):
    if request.method != "GET":
        return HttpResponseNotAllowed(["GET"])

    secret = os.getenv("CRON_SECRET", "")
    authorization = request.headers.get("Authorization", "")
    if not secret or not secrets.compare_digest(authorization, f"Bearer {secret}"):
        return HttpResponse(status=401)
    return None


def delete_expired_pending_accounts_cron(request):
    if rejection := _unauthorized_or_not_allowed(request):
        return rejection

    deleted = delete_expired_pending_accounts()
    return HttpResponse(f"Contas pendentes removidas: {deleted}.")


def send_pending_emails_cron(request):
    if rejection := _unauthorized_or_not_allowed(request):
        return rejection

    sent = deliver_pending_emails(limit=50)
    purge_finished_emails()
    return HttpResponse(f"E-mails enviados: {sent}.")


def close_expired_quotes_cron(request):
    if rejection := _unauthorized_or_not_allowed(request):
        return rejection

    closed = close_expired_quotes()
    return HttpResponse(f"Cotações encerradas: {closed}.")
