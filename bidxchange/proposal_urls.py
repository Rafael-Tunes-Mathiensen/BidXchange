from django.urls import path

from .views.proposals import (
    ProposalCompareView,
    ProposalDetailView,
    ProposalListView,
    ProposalSelectView,
    ProposalSubmitView,
)

app_name = "proposals"

urlpatterns = [
    path("", ProposalListView.as_view(), name="list"),
    path("enviar/<uuid:quote_id>/", ProposalSubmitView.as_view(), name="submit"),
    path("comparar/<uuid:quote_id>/", ProposalCompareView.as_view(), name="compare"),
    path("<uuid:proposal_id>/", ProposalDetailView.as_view(), name="detail"),
    path("<uuid:proposal_id>/selecionar/", ProposalSelectView.as_view(), name="select"),
]
