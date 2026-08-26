"""Propostas comerciais e avaliacoes de fornecedores."""

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q

from bidxchange.models.base import UUIDTimeStampedModel


class Proposal(UUIDTimeStampedModel):
    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Ativa"
        SUPERSEDED = "SUPERSEDED", "Substituída"
        WITHDRAWN = "WITHDRAWN", "Retirada"
        SELECTED = "SELECTED", "Selecionada"
        REJECTED = "REJECTED", "Não selecionada"

    quote = models.ForeignKey(
        "bidxchange.Quote",
        on_delete=models.CASCADE,
        related_name="proposals",
    )
    supplier = models.ForeignKey(
        "accounts.Organization",
        on_delete=models.PROTECT,
        related_name="proposals",
    )
    submitted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="submitted_proposals",
    )
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    delivery_date = models.DateField()
    payment_terms = models.CharField(max_length=100)
    brand = models.CharField(max_length=100, blank=True)
    notes = models.TextField(blank=True)
    issues_tax_document = models.BooleanField()
    status = models.CharField(max_length=15, choices=Status, default=Status.ACTIVE)
    supersedes = models.OneToOneField(
        "self",
        on_delete=models.PROTECT,
        related_name="replacement",
        blank=True,
        null=True,
    )

    class Meta:
        db_table = "proposals_proposal"
        ordering = ["amount", "created_at"]
        constraints = [
            models.CheckConstraint(
                condition=Q(amount__gt=0),
                name="proposals_amount_positive",
            ),
            models.UniqueConstraint(
                fields=["quote", "supplier"],
                condition=Q(status="ACTIVE"),
                name="proposals_one_active_per_supplier_quote",
            ),
        ]
        indexes = [
            models.Index(fields=["quote", "status", "amount"]),
            models.Index(fields=["supplier", "created_at"]),
        ]

    def clean(self) -> None:
        super().clean()
        errors = {}
        if self.supplier_id and self.supplier.kind != "SUPPLIER":
            errors["supplier"] = "A organização deve ser fornecedora."
        if self.supersedes_id:
            if self.supersedes.quote_id != self.quote_id:
                errors["supersedes"] = "A proposta anterior deve ser da mesma cotação."
            elif self.supersedes.supplier_id != self.supplier_id:
                errors["supersedes"] = (
                    "A proposta anterior deve ser do mesmo fornecedor."
                )
        if errors:
            raise ValidationError(errors)

    def __str__(self) -> str:
        return f"{self.supplier} - {self.quote}: R$ {self.amount}"


class SupplierReview(UUIDTimeStampedModel):
    quote = models.OneToOneField(
        "bidxchange.Quote",
        on_delete=models.CASCADE,
        related_name="supplier_review",
    )
    supplier = models.ForeignKey(
        "accounts.Organization",
        on_delete=models.PROTECT,
        related_name="reviews_received",
    )
    evaluator = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="supplier_reviews_created",
    )
    rating = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)]
    )
    comment = models.TextField(blank=True)

    class Meta:
        db_table = "proposals_supplierreview"
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["supplier", "created_at"])]
        constraints = [
            models.CheckConstraint(
                condition=Q(rating__gte=1, rating__lte=5),
                name="proposals_review_rating_between_1_5",
            )
        ]

    def clean(self) -> None:
        super().clean()
        errors = {}
        if self.supplier_id and self.supplier.kind != "SUPPLIER":
            errors["supplier"] = "A organização deve ser fornecedora."
        if self.quote_id and self.quote.winning_proposal_id:
            if self.quote.winning_proposal.supplier_id != self.supplier_id:
                errors["supplier"] = "Avalie o fornecedor vencedor da cotação."
        if errors:
            raise ValidationError(errors)

    def __str__(self) -> str:
        return f"{self.supplier} - {self.rating}/5"
