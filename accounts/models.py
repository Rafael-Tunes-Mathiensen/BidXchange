"""Usuários, organizações e permissões institucionais."""

import uuid

from django.contrib.auth.base_user import BaseUserManager
from django.contrib.auth.models import AbstractUser
from django.core.validators import RegexValidator
from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower
from django.utils.crypto import salted_hmac

from accounts.address import BRAZIL_STATES
from bidxchange.models.base import UUIDTimeStampedModel

ACCOUNT_EMAIL_MAX_LENGTH = 100


class AuthenticationRateLimit(models.Model):
    """Janela compartilhada de tentativas, identificada apenas por digest."""

    key = models.CharField(max_length=96, primary_key=True)
    attempts = models.PositiveIntegerField(default=0)
    expires_at = models.DateTimeField(db_index=True)

    def __str__(self) -> str:
        return f"Limite de autenticação: {self.key}"


class UserManager(BaseUserManager):
    """Crie contas autenticadas exclusivamente por e-mail."""

    use_in_migrations = True

    def _create_user(self, email, password, **extra_fields):
        if not email:
            raise ValueError("O e-mail é obrigatório.")
        email = self.normalize_email(email).lower()
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        return self._create_user(email, password, **extra_fields)

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        if extra_fields.get("is_staff") is not True:
            raise ValueError("Superusuários precisam ter is_staff=True.")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Superusuários precisam ter is_superuser=True.")
        return self._create_user(email, password, **extra_fields)


class User(AbstractUser):
    """Usuário autenticável, identificado por UUID e vinculado a organizações."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    username = None
    first_name = None
    last_name = None
    email = models.EmailField(
        "e-mail",
        max_length=ACCOUNT_EMAIL_MAX_LENGTH,
        unique=True,
    )
    full_name = models.CharField("nome completo", max_length=150)
    email_verified_at = models.DateTimeField(
        "e-mail confirmado em",
        blank=True,
        null=True,
    )
    access_revoked_at = models.DateTimeField(
        "acesso revogado em", blank=True, null=True, editable=False
    )

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["full_name"]

    objects = UserManager()

    class Meta(AbstractUser.Meta):
        constraints = [
            models.UniqueConstraint(
                Lower("email"),
                condition=~Q(email=""),
                name="accounts_user_email_ci_unique",
            )
        ]

    def get_full_name(self) -> str:
        return self.full_name.strip()

    def get_short_name(self) -> str:
        return self.get_full_name().split(maxsplit=1)[0]

    @property
    def is_registration_pending(self) -> bool:
        return (
            not self.is_active
            and self.email_verified_at is None
            and self.access_revoked_at is None
        )

    def _get_session_auth_hash(self, secret=None):
        base_hash = super()._get_session_auth_hash(secret=secret)
        if self.access_revoked_at is None:
            return base_hash
        return salted_hmac(
            "accounts.User.access_revoked_at",
            f"{base_hash}:{self.access_revoked_at.isoformat()}",
            secret=secret,
            algorithm="sha256",
        ).hexdigest()

    def __str__(self) -> str:
        return self.get_full_name() or self.email


class Organization(UUIDTimeStampedModel):
    """Pessoa jurídica participante como instituição ou fornecedor."""

    class Kind(models.TextChoices):
        INSTITUTION = "INSTITUTION", "Instituição de ensino"
        SUPPLIER = "SUPPLIER", "Fornecedor"

    cnpj_validator = RegexValidator(
        regex=r"^\d{14}$",
        message="Informe o CNPJ somente com os 14 dígitos.",
    )

    kind = models.CharField(max_length=20, choices=Kind)
    legal_name = models.CharField(max_length=150)
    trade_name = models.CharField(max_length=150, blank=True)
    cnpj = models.CharField(max_length=14, unique=True, validators=[cnpj_validator])
    email = models.EmailField(max_length=ACCOUNT_EMAIL_MAX_LENGTH)
    phone = models.CharField(max_length=16)
    address = models.CharField(max_length=600)
    # Campos vazios preservam os cadastros anteriores, sem inferir seu endereço.
    postal_code = models.CharField(
        max_length=8,
        blank=True,
        validators=[RegexValidator(r"^[0-9]{8}$", "Informe um CEP com 8 dígitos.")],
    )
    street = models.CharField("logradouro", max_length=150, blank=True)
    number = models.CharField("número", max_length=20, blank=True)
    complement = models.CharField("complemento", max_length=100, blank=True)
    district = models.CharField("bairro", max_length=100, blank=True)
    city = models.CharField("cidade", max_length=100, blank=True)
    state = models.CharField(
        "UF", max_length=2, blank=True, choices=[(uf, uf) for uf in BRAZIL_STATES]
    )
    # Complementa as categorias de bidxchange.SupplierCategory quando nenhuma
    # opção do catálogo descreve o fornecedor.
    other_supplier_category = models.CharField(
        "outra categoria de fornecimento", max_length=100, blank=True
    )
    is_verified = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["legal_name"]
        indexes = [models.Index(fields=["kind", "is_active"])]

    def __str__(self) -> str:
        return self.trade_name or self.legal_name


class OrganizationMembership(UUIDTimeStampedModel):
    """Vínculo de um usuário com uma organização e seu nível de permissão."""

    class Role(models.TextChoices):
        OWNER = "OWNER", "Administrador da organização"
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


class EmailVerificationToken(UUIDTimeStampedModel):
    """Token opaco, armazenado apenas como resumo, para confirmar um e-mail."""

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="email_verification_tokens",
    )
    token_hash = models.CharField(max_length=64, unique=True, editable=False)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["user", "used_at", "expires_at"])]

    def __str__(self) -> str:
        return f"Confirmação de {self.user.email}"


class OrganizationEmailVerificationToken(UUIDTimeStampedModel):
    """Token opaco para confirmar uma troca do e-mail da organização."""

    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="email_verification_tokens",
    )
    requested_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        related_name="organization_email_verifications_requested",
        blank=True,
        null=True,
    )
    email = models.EmailField(max_length=ACCOUNT_EMAIL_MAX_LENGTH)
    token_hash = models.CharField(max_length=64, unique=True, editable=False)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["organization", "used_at", "expires_at"]),
        ]

    def __str__(self) -> str:
        return f"Troca de e-mail de {self.organization}"


class TeamInvitation(UUIDTimeStampedModel):
    """Convite de acesso que vincula ou cria uma conta somente no aceite."""

    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="team_invitations",
    )
    email = models.EmailField(max_length=ACCOUNT_EMAIL_MAX_LENGTH)
    role = models.CharField(max_length=20, choices=OrganizationMembership.Role)
    invited_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        related_name="team_invitations_sent",
        blank=True,
        null=True,
    )
    accepted_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        related_name="team_invitations_accepted",
        blank=True,
        null=True,
    )
    token_hash = models.CharField(max_length=64, unique=True, editable=False)
    expires_at = models.DateTimeField()
    sent_at = models.DateTimeField()
    accepted_at = models.DateTimeField(blank=True, null=True)
    revoked_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "email"],
                condition=models.Q(accepted_at__isnull=True, revoked_at__isnull=True),
                name="accounts_one_pending_invite_per_org_email",
            )
        ]
        indexes = [
            models.Index(fields=["organization", "accepted_at", "revoked_at"]),
            models.Index(fields=["email", "expires_at"]),
        ]

    def __str__(self) -> str:
        return f"Convite para {self.email} - {self.organization}"


class SupplierInvitation(UUIDTimeStampedModel):
    """Convite de uma instituição para um fornecedor se cadastrar."""

    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="supplier_invitations",
    )
    email = models.EmailField(max_length=ACCOUNT_EMAIL_MAX_LENGTH)
    invited_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        related_name="supplier_invitations_sent",
        blank=True,
        null=True,
    )
    accepted_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        related_name="supplier_invitations_accepted",
        blank=True,
        null=True,
    )
    token_hash = models.CharField(max_length=64, unique=True, editable=False)
    expires_at = models.DateTimeField()
    sent_at = models.DateTimeField()
    accepted_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "email"],
                condition=models.Q(accepted_at__isnull=True),
                name="accounts_one_pending_supplier_invite_per_org_email",
            )
        ]
        indexes = [models.Index(fields=["email", "expires_at"])]

    def __str__(self) -> str:
        return f"Convite de fornecedor para {self.email} - {self.organization}"


class EmailOutbox(UUIDTimeStampedModel):
    """Mensagem transacional gravada com a operação e entregue por retentativas."""

    class Status(models.TextChoices):
        PENDING = "pending", "Pendente"
        SENT = "sent", "Enviado"
        FAILED = "failed", "Falhou"

    recipient = models.EmailField(max_length=ACCOUNT_EMAIL_MAX_LENGTH)
    subject = models.CharField(max_length=255)
    text_body = models.TextField(blank=True)
    html_body = models.TextField(blank=True)
    status = models.CharField(
        max_length=10, choices=Status, default=Status.PENDING, db_index=True
    )
    attempts = models.PositiveSmallIntegerField(default=0)
    next_attempt_at = models.DateTimeField()
    locked_until = models.DateTimeField(blank=True, null=True)
    sent_at = models.DateTimeField(blank=True, null=True)
    last_error = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["created_at"]
        indexes = [models.Index(fields=["status", "next_attempt_at"])]

    def __str__(self) -> str:
        return f"E-mail {self.status} para {self.recipient}"
