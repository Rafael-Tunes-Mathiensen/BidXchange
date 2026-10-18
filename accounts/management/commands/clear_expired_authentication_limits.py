"""Remova somente janelas de autenticação já expiradas."""

from django.core.management.base import BaseCommand
from django.utils import timezone

from accounts.models import AuthenticationRateLimit


class Command(BaseCommand):
    help = "Remover contadores expirados de autenticação sem afetar janelas ativas."

    def handle(self, *args, **options):
        count, _ = AuthenticationRateLimit.objects.filter(
            expires_at__lte=timezone.now()
        ).delete()
        self.stdout.write(f"Janelas expiradas removidas: {count}.")
