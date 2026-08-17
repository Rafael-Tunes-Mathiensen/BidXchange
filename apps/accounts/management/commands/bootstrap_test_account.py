"""Crie as contas usadas nos testes manuais do ambiente vazio."""

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.db.models.deletion import ProtectedError

from apps.accounts.models import Organization, OrganizationMembership


class Command(BaseCommand):
    help = "Cria as contas de teste e organizações simuladas do ambiente vazio."

    def add_arguments(self, parser):
        parser.add_argument("--email", required=True)
        parser.add_argument("--password", required=True)
        parser.add_argument("--name", default="Administrador de Testes")
        parser.add_argument("--etec-email", default="etec@bidxchange.local")
        parser.add_argument("--etec-password", default="Etec-Teste-2026!")
        parser.add_argument("--nestle-email", default="nestle@bidxchange.local")
        parser.add_argument("--nestle-password", default="Nestle-Teste-2026!")

    @transaction.atomic
    def handle(self, *args, **options):
        user_model = get_user_model()
        email = options["email"].strip().lower()
        password = options["password"]
        full_name = options["name"].strip()

        if not email or not full_name:
            raise CommandError("Informe um e-mail e nome válidos.")

        user, created = self.create_user(
            user_model,
            email=email,
            full_name=full_name,
            password=password,
            account_type=user_model.AccountType.ADMIN,
            is_staff=True,
            is_superuser=True,
        )

        self.remove_legacy_admin_relationships(user)

        etec_user, _ = self.create_user(
            user_model,
            email=options["etec_email"],
            full_name="Responsável Etec",
            password=options["etec_password"],
            account_type=user_model.AccountType.INSTITUTION,
            is_staff=False,
            is_superuser=False,
        )
        self.create_organization_membership(
            etec_user,
            {
                "kind": Organization.Kind.INSTITUTION,
                "legal_name": "Etec — Escola Técnica de Testes",
                "trade_name": "Etec de Testes",
                "cnpj": "00000000000353",
                "email": etec_user.email,
                "address": "Avenida da Educação, 100",
            },
        )

        nestle_user, _ = self.create_user(
            user_model,
            email=options["nestle_email"],
            full_name="Responsável Nestlé",
            password=options["nestle_password"],
            account_type=user_model.AccountType.SUPPLIER,
            is_staff=False,
            is_superuser=False,
        )
        self.create_organization_membership(
            nestle_user,
            {
                "kind": Organization.Kind.SUPPLIER,
                "legal_name": "Nestlé — Fornecedor de Testes",
                "trade_name": "Nestlé de Testes",
                "cnpj": "00000000000434",
                "email": nestle_user.email,
                "address": "Rua da Indústria, 200",
            },
        )

        action = "criada" if created else "atualizada"
        self.stdout.write(self.style.SUCCESS(f"Conta administradora {action}: {email}"))
        self.stdout.write(self.style.SUCCESS(f"Conta Etec criada: {etec_user.email}"))
        self.stdout.write(
            self.style.SUCCESS(f"Conta Nestlé criada: {nestle_user.email}")
        )

    @staticmethod
    def create_user(
        user_model,
        *,
        email,
        full_name,
        password,
        account_type,
        is_staff,
        is_superuser,
    ):
        user, created = user_model.objects.get_or_create(
            email=email.strip().lower(),
            defaults={"full_name": full_name},
        )
        user.full_name = full_name
        user.account_type = account_type
        user.is_active = True
        user.is_staff = is_staff
        user.is_superuser = is_superuser
        user.set_password(password)
        user.save()
        return user, created

    @staticmethod
    def create_organization_membership(user, defaults):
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

    @staticmethod
    def remove_legacy_admin_relationships(user):
        """Remove apenas os vínculos de organização criados para o admin de testes."""

        legacy_organizations = Organization.objects.filter(
            cnpj__in=("00000000000191", "00000000000272")
        )
        OrganizationMembership.objects.filter(
            user=user,
            organization__in=legacy_organizations,
        ).delete()
        for organization in legacy_organizations.filter(memberships__isnull=True):
            try:
                with transaction.atomic():
                    organization.delete()
            except ProtectedError:
                # Preserve historical records, such as quotations, that still
                # reference a legacy organization.
                continue
