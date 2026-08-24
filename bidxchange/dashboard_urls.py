"""Namespace estavel da visao geral, implementado pelo app core."""

from django.urls import path

from .views.core import DashboardView

app_name = "dashboard"

urlpatterns = [path("", DashboardView.as_view(), name="index")]
