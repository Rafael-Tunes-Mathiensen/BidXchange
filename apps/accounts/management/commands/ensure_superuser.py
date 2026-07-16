"""Crie ou atualize um superusuario a partir de variaveis de ambiente."""

import os

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ImproperlyConfigured, ValidationError
from django.core.management.base import BaseCommand
from django.db import transaction


def required_env(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise ImproperlyConfigured(f"Defina a variavel obrigatoria {name}.")
    return value


class Command(BaseCommand):
    help = "Cria ou atualiza um superusuario sem registrar a senha no codigo."

    @transaction.atomic
    def handle(self, *args, **options) -> None:
        username = required_env("DJANGO_SUPERUSER_USERNAME")
        email = required_env("DJANGO_SUPERUSER_EMAIL")
        password = required_env("DJANGO_SUPERUSER_PASSWORD")
        user_model = get_user_model()

        user, created = user_model.objects.select_for_update().get_or_create(
            username=username,
            defaults={"email": email},
        )
        user.email = email
        user.is_active = True
        user.is_staff = True
        user.is_superuser = True
        if hasattr(user, "account_type"):
            user.account_type = user_model.AccountType.ADMIN

        try:
            validate_password(password, user=user)
        except ValidationError as exc:
            self.stderr.write(
                self.style.WARNING(
                    "A senha temporaria nao atende aos validadores: "
                    + " ".join(exc.messages)
                )
            )

        user.set_password(password)
        user.save()

        action = "criado" if created else "atualizado"
        self.stdout.write(self.style.SUCCESS(f"Superusuario {username} {action}."))
