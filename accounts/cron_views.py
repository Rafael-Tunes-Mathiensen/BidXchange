"""Entrada autenticada para manutenção agendada pela Vercel."""

import os
import secrets

from django.http import HttpResponse, HttpResponseNotAllowed

from accounts.services.cleanup import delete_expired_pending_accounts


def delete_expired_pending_accounts_cron(request):
    if request.method != "GET":
        return HttpResponseNotAllowed(["GET"])

    secret = os.getenv("CRON_SECRET", "")
    authorization = request.headers.get("Authorization", "")
    if not secret or not secrets.compare_digest(authorization, f"Bearer {secret}"):
        return HttpResponse(status=401)

    deleted = delete_expired_pending_accounts()
    return HttpResponse(f"Contas pendentes removidas: {deleted}.")
