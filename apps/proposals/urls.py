from django.urls import path

from .views import ProposalCompareView, ProposalDetailView, ProposalListView

app_name = "proposals"

urlpatterns = [
    path("", ProposalListView.as_view(), name="list"),
    path("comparar/", ProposalCompareView.as_view(), name="compare"),
    path("<slug:proposal_slug>/", ProposalDetailView.as_view(), name="detail"),
]
