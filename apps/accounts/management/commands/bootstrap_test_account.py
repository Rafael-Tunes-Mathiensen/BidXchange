"""Crie a conta única usada nos testes manuais do ambiente vazio."""

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.accounts.models import Organization, OrganizationMembership


class Command(BaseCommand):
    help = "Cria a conta de teste com uma escola e um fornecedor controlados."

    def add_arguments(self, parser):
        parser.add_argument("--email", required=True)
        parser.add_argument("--password", required=True)
        parser.add_argument("--name", default="Administrador de Testes")

    @transaction.atomic
    def handle(self, *args, **options):
        user_model = get_user_model()
        email = options["email"].strip().lower()
        password = options["password"]
        full_name = options["name"].strip()

        if not email or not full_name:
            raise CommandError("Informe um e-mail e nome válidos.")

        user, created = user_model.objects.get_or_create(
            email=email,
            defaults={"full_name": full_name},
        )
        user.full_name = full_name
        user.account_type = user_model.AccountType.ADMIN
        user.is_active = True
        user.is_staff = True
        user.is_superuser = True
        user.set_password(password)
        user.save()

        organizations = (
            {
                "kind": Organization.Kind.INSTITUTION,
                "legal_name": "Escola de Testes BidXchange",
                "trade_name": "Escola de Testes",
                "cnpj": "00000000000191",
                "email": email,
                "address": "Ambiente de testes, 1",
            },
            {
                "kind": Organization.Kind.SUPPLIER,
                "legal_name": "Fornecedor de Testes BidXchange",
                "trade_name": "Fornecedor de Testes",
                "cnpj": "00000000000272",
                "email": email,
                "address": "Ambiente de testes, 2",
            },
        )
        for defaults in organizations:
            organization, _ = Organization.objects.update_or_create(
                cnpj=defaults["cnpj"],
                defaults={**defaults, "is_active": True, "is_verified": True},
            )
            OrganizationMembership.objects.update_or_create(
                organization=organization,
                user=user,
                defaults={
                    "role": OrganizationMembership.Role.OWNER,
                    "is_active": True,
                },
            )

        action = "criada" if created else "atualizada"
        self.stdout.write(self.style.SUCCESS(f"Conta de testes {action}: {email}"))
