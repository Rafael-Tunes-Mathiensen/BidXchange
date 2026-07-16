"""Usuarios, organizacoes e permissoes institucionais."""

import uuid

from django.contrib.auth.models import AbstractUser
from django.core.validators import RegexValidator
from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower

from apps.core.models import UUIDTimeStampedModel


class User(AbstractUser):
    """Usuario autenticavel, identificado por UUID e vinculado a organizacoes."""

    class AccountType(models.TextChoices):
        ADMIN = "ADMIN", "Administrador"
        INSTITUTION = "INSTITUTION", "Instituicao de ensino"
        SUPPLIER = "SUPPLIER", "Fornecedor"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    account_type = models.CharField(
        max_length=20,
        choices=AccountType,
        default=AccountType.INSTITUTION,
    )

    class Meta(AbstractUser.Meta):
        constraints = [
            models.UniqueConstraint(
                Lower("email"),
                condition=~Q(email=""),
                name="accounts_user_email_ci_unique",
            )
        ]

    def __str__(self) -> str:
        return self.get_full_name() or self.get_username()


class Organization(UUIDTimeStampedModel):
    """Pessoa juridica participante como instituicao ou fornecedor."""

    class Kind(models.TextChoices):
        INSTITUTION = "INSTITUTION", "Instituicao de ensino"
        SUPPLIER = "SUPPLIER", "Fornecedor"

    cnpj_validator = RegexValidator(
        regex=r"^\d{14}$",
        message="Informe o CNPJ somente com os 14 digitos.",
    )

    kind = models.CharField(max_length=20, choices=Kind)
    legal_name = models.CharField(max_length=150)
    trade_name = models.CharField(max_length=150, blank=True)
    cnpj = models.CharField(max_length=14, unique=True, validators=[cnpj_validator])
    email = models.EmailField()
    phone = models.CharField(max_length=20, blank=True)
    address = models.CharField(max_length=255)
    is_verified = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["legal_name"]
        indexes = [models.Index(fields=["kind", "is_active"])]

    def __str__(self) -> str:
        return self.trade_name or self.legal_name


class OrganizationMembership(UUIDTimeStampedModel):
    """Vinculo de um usuario com uma organizacao e seu nivel de permissao."""

    class Role(models.TextChoices):
        OWNER = "OWNER", "Administrador da organizacao"
        REQUESTER = "REQUESTER", "Solicitante"
        APPROVER = "APPROVER", "Aprovador"
        MEMBER = "MEMBER", "Membro"

    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="memberships",
    )
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="organization_memberships",
    )
    role = models.CharField(max_length=20, choices=Role, default=Role.MEMBER)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["organization", "user"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "user"],
                name="accounts_membership_org_user_unique",
            ),
            models.UniqueConstraint(
                fields=["organization"],
                condition=Q(role="OWNER", is_active=True),
                name="accounts_one_active_owner_per_org",
            ),
        ]
        indexes = [models.Index(fields=["user", "is_active"])]

    def __str__(self) -> str:
        return f"{self.user} - {self.organization} ({self.get_role_display()})"

    @property
    def role_label(self) -> str:
        labels = {
            self.Role.OWNER: "Administrador da organização",
            self.Role.REQUESTER: "Solicitante",
            self.Role.APPROVER: "Aprovador",
            self.Role.MEMBER: "Membro",
        }
        return labels[self.role]
