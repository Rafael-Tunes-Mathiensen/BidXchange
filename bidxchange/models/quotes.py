"""Categorias, cotações, favoritos e votações internas."""

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q
from django.utils import timezone

from bidxchange.models.base import UUIDTimeStampedModel


class Category(UUIDTimeStampedModel):
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=120, unique=True)
    description = models.TextField("produtos", blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "quotes_category"
        ordering = ["name"]
        verbose_name = "categoria"
        verbose_name_plural = "categorias"

    def __str__(self) -> str:
        return self.name


class SupplierCategory(UUIDTimeStampedModel):
    supplier = models.ForeignKey(
        "accounts.Organization",
        on_delete=models.CASCADE,
        related_name="supplier_categories",
    )
    category = models.ForeignKey(
        Category,
        on_delete=models.CASCADE,
        related_name="suppliers",
    )

    class Meta:
        db_table = "quotes_suppliercategory"
        constraints = [
            models.UniqueConstraint(
                fields=["supplier", "category"],
                name="quotes_supplier_category_unique",
            )
        ]

    def clean(self) -> None:
        super().clean()
        if self.supplier_id and self.supplier.kind != "SUPPLIER":
            raise ValidationError({"supplier": "A organização deve ser fornecedora."})

    def __str__(self) -> str:
        return f"{self.supplier} - {self.category}"


class Quote(UUIDTimeStampedModel):
    class Urgency(models.TextChoices):
        NORMAL = "NORMAL", "Normal"
        URGENT = "URGENT", "Urgente"

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Rascunho"
        OPEN = "OPEN", "Aberta"
        CLOSED_WITH_WINNER = "CLOSED_WITH_WINNER", "Encerrada com escolha"
        CLOSED_WITHOUT_WINNER = "CLOSED_WITHOUT_WINNER", "Encerrada sem escolha"
        CANCELLED = "CANCELLED", "Cancelada"

    institution = models.ForeignKey(
        "accounts.Organization",
        on_delete=models.PROTECT,
        related_name="quotes",
    )
    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name="quotes",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_quotes",
    )
    title = models.CharField(max_length=150)
    description = models.TextField()
    quantity = models.DecimalField(max_digits=12, decimal_places=3)
    unit = models.CharField(max_length=30)
    urgency = models.CharField(
        max_length=10,
        choices=Urgency,
        default=Urgency.NORMAL,
    )
    opens_at = models.DateTimeField()
    closes_at = models.DateTimeField()
    delivery_deadline = models.DateField()
    status = models.CharField(max_length=30, choices=Status, default=Status.DRAFT)
    winning_proposal = models.OneToOneField(
        "bidxchange.Proposal",
        on_delete=models.SET_NULL,
        related_name="won_quote",
        blank=True,
        null=True,
    )
    closed_at = models.DateTimeField(blank=True, null=True)
    # Critérios de escolha definidos pela instituição; vazio usa os sugeridos.
    decision_preferences = models.JSONField(blank=True, null=True)

    class Meta:
        db_table = "quotes_quote"
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=Q(quantity__gt=0),
                name="quotes_quote_quantity_positive",
            ),
            models.CheckConstraint(
                condition=Q(closes_at__gt=F("opens_at")),
                name="quotes_quote_closes_after_opens",
            ),
        ]
        indexes = [
            models.Index(fields=["status", "closes_at"]),
            models.Index(fields=["institution", "status"]),
            models.Index(fields=["category", "status"]),
        ]

    def clean(self) -> None:
        super().clean()
        errors = {}
        if self.institution_id and self.institution.kind != "INSTITUTION":
            errors["institution"] = "A organização deve ser uma instituição."
        if self.winning_proposal_id:
            if self.winning_proposal.quote_id != self.pk:
                errors["winning_proposal"] = "A proposta deve pertencer à cotação."
        if errors:
            raise ValidationError(errors)

    def __str__(self) -> str:
        return self.title

    @property
    def code(self) -> str:
        return f"BX-{str(self.pk).split('-')[0].upper()}"

    @property
    def is_accepting_proposals(self) -> bool:
        now = timezone.now()
        return (
            self.status == self.Status.OPEN
            and self.opens_at <= now
            and self.closes_at > now
            and self.institution.is_active
        )


class FavoriteSupplier(UUIDTimeStampedModel):
    institution = models.ForeignKey(
        "accounts.Organization",
        on_delete=models.CASCADE,
        related_name="favorite_suppliers",
    )
    supplier = models.ForeignKey(
        "accounts.Organization",
        on_delete=models.CASCADE,
        related_name="favorited_by",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="favorite_suppliers_created",
    )

    class Meta:
        db_table = "quotes_favoritesupplier"
        constraints = [
            models.UniqueConstraint(
                fields=["institution", "supplier"],
                name="quotes_favorite_institution_supplier_unique",
            ),
            models.CheckConstraint(
                condition=~Q(institution=F("supplier")),
                name="quotes_favorite_distinct_organizations",
            ),
        ]

    def clean(self) -> None:
        super().clean()
        errors = {}
        if self.institution_id and self.institution.kind != "INSTITUTION":
            errors["institution"] = "A organização deve ser uma instituição."
        if self.supplier_id and self.supplier.kind != "SUPPLIER":
            errors["supplier"] = "A organização deve ser fornecedora."
        if errors:
            raise ValidationError(errors)

    def __str__(self) -> str:
        return f"{self.institution} favoritou {self.supplier}"


class InternalPoll(UUIDTimeStampedModel):
    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Rascunho"
        OPEN = "OPEN", "Aberta"
        CLOSED = "CLOSED", "Encerrada"

    quote = models.ForeignKey(Quote, on_delete=models.CASCADE, related_name="polls")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_polls",
    )
    title = models.CharField(max_length=150)
    description = models.TextField()
    closes_at = models.DateTimeField()
    status = models.CharField(max_length=10, choices=Status, default=Status.DRAFT)
    closed_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        db_table = "quotes_internalpoll"
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["status", "closes_at"])]

    def __str__(self) -> str:
        return self.title

    @property
    def is_open(self) -> bool:
        """Treat an expired poll as closed without waiting for a background job."""

        return self.status == self.Status.OPEN and self.closes_at > timezone.now()

    @property
    def effective_status_label(self) -> str:
        if self.status == self.Status.OPEN and not self.is_open:
            return self.Status.CLOSED.label
        return self.get_status_display()


class PollOption(UUIDTimeStampedModel):
    poll = models.ForeignKey(
        InternalPoll,
        on_delete=models.CASCADE,
        related_name="options",
    )
    label = models.CharField(max_length=180)
    proposal = models.ForeignKey(
        "bidxchange.Proposal",
        on_delete=models.CASCADE,
        related_name="poll_options",
        blank=True,
        null=True,
    )

    class Meta:
        db_table = "quotes_polloption"
        ordering = ["created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["poll", "proposal"],
                condition=Q(proposal__isnull=False),
                name="quotes_poll_option_proposal_unique",
            ),
            models.UniqueConstraint(
                fields=["poll", "label"],
                condition=Q(proposal__isnull=True),
                name="quotes_poll_option_free_label_unique",
            ),
        ]

    def clean(self) -> None:
        super().clean()
        if self.proposal_id and self.proposal.quote_id != self.poll.quote_id:
            raise ValidationError(
                {"proposal": "A proposta deve pertencer à cotação da votação."}
            )

    def __str__(self) -> str:
        return self.label


class PollParticipant(UUIDTimeStampedModel):
    poll = models.ForeignKey(
        InternalPoll,
        on_delete=models.CASCADE,
        related_name="participants",
    )
    membership = models.ForeignKey(
        "accounts.OrganizationMembership",
        on_delete=models.PROTECT,
        related_name="poll_participations",
    )

    class Meta:
        db_table = "quotes_pollparticipant"
        constraints = [
            models.UniqueConstraint(
                fields=["poll", "membership"],
                name="quotes_poll_participant_unique",
            )
        ]

    def clean(self) -> None:
        super().clean()
        if (
            self.membership_id
            and self.poll_id
            and self.membership.organization_id != self.poll.quote.institution_id
        ):
            raise ValidationError(
                {"membership": "O membro deve pertencer à instituição da cotação."}
            )

    def __str__(self) -> str:
        return f"{self.membership} - {self.poll}"


class PollVote(UUIDTimeStampedModel):
    participant = models.ForeignKey(
        PollParticipant,
        on_delete=models.CASCADE,
        related_name="votes",
    )
    option = models.ForeignKey(
        PollOption,
        on_delete=models.CASCADE,
        related_name="votes",
    )

    class Meta:
        db_table = "quotes_pollvote"
        constraints = [
            models.UniqueConstraint(
                fields=["participant"],
                name="quotes_one_vote_per_participant",
            )
        ]

    def clean(self) -> None:
        super().clean()
        if self.participant_id and self.option_id:
            if self.participant.poll_id != self.option.poll_id:
                raise ValidationError(
                    {"option": "A opção deve pertencer à votação do participante."}
                )

    def __str__(self) -> str:
        return f"{self.participant} votou em {self.option}"
