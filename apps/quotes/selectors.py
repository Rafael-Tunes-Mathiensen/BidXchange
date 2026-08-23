"""Consultas reutilizaveis do dominio de cotacoes."""

from django.db.models import Avg

from apps.quotes.models import FavoriteSupplier, InternalPoll


def favorite_suppliers_for(institution):
    return (
        FavoriteSupplier.objects.filter(institution=institution)
        .select_related("supplier")
        .prefetch_related("supplier__supplier_categories__category")
        .annotate(rating=Avg("supplier__reviews_received__rating"))
    )


def polls_for(institution):
    return (
        InternalPoll.objects.filter(quote__institution=institution)
        .select_related("quote")
        .prefetch_related("participants")
    )
