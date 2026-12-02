"""Encerre cotações cuja janela de decisão terminou."""

from django.core.management.base import BaseCommand

from bidxchange.services.quotes import close_expired_quotes


class Command(BaseCommand):
    help = "Encerrar cotações abertas após o prazo e a janela de decisão."

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=200)

    def handle(self, *args, **options):
        closed = close_expired_quotes(limit=options["limit"])
        self.stdout.write(f"Cotações encerradas: {closed}.")
