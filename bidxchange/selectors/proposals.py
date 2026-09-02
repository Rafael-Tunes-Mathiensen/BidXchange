"""Consultas reutilizáveis do domínio de propostas e avaliações."""

from bidxchange.models import Quote, SupplierReview


def completed_quotes_for(institution):
    return Quote.objects.filter(
        institution=institution,
        status=Quote.Status.CLOSED_WITH_WINNER,
        winning_proposal__isnull=False,
    ).select_related("winning_proposal__supplier")


def reviews_received_by(supplier):
    return SupplierReview.objects.filter(supplier=supplier).select_related("quote")
