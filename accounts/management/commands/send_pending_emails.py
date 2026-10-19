"""Entregue e-mails pendentes da fila e remova registros antigos."""

from django.core.management.base import BaseCommand

from accounts.services.outbox import deliver_pending_emails, purge_finished_emails


class Command(BaseCommand):
    help = "Enviar e-mails transacionais pendentes com retentativas."

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=50)

    def handle(self, *args, **options):
        sent = deliver_pending_emails(limit=options["limit"])
        purged = purge_finished_emails()
        self.stdout.write(f"E-mails enviados: {sent}. Registros removidos: {purged}.")
