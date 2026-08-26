from django.urls import path

from .views.quotes import (
    QuoteCloseView,
    QuoteCreateView,
    QuoteDetailView,
    QuoteListView,
    QuoteUpdateView,
)

app_name = "quotes"

urlpatterns = [
    path("", QuoteListView.as_view(), name="list"),
    path("nova/", QuoteCreateView.as_view(), name="create"),
    path("<uuid:quote_id>/", QuoteDetailView.as_view(), name="detail"),
    path("<uuid:quote_id>/editar/", QuoteUpdateView.as_view(), name="update"),
    path("<uuid:quote_id>/encerrar/", QuoteCloseView.as_view(), name="close"),
]
