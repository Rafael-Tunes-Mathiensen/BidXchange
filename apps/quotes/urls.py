from django.urls import path

from .views import QuoteCreateView, QuoteDetailView, QuoteListView

app_name = "quotes"

urlpatterns = [
    path("", QuoteListView.as_view(), name="list"),
    path("nova/", QuoteCreateView.as_view(), name="create"),
    path("<slug:quote_slug>/", QuoteDetailView.as_view(), name="detail"),
]
