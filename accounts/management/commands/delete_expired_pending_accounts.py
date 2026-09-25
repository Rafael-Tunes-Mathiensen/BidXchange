"""Execute a limpeza de contas não confirmadas em ambiente restrito."""

from django.core.management.base import BaseCommand

from accounts.services.cleanup import delete_expired_pending_accounts


class Command(BaseCommand):
    help = "Remove contas pendentes de verificação há pelo menos três dias."

    def handle(self, *args, **options):
        deleted = delete_expired_pending_accounts()
        self.stdout.write(self.style.SUCCESS(f"Contas pendentes removidas: {deleted}."))
