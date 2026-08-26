"""Rotas disponíveis somente após a autenticação."""

from django.contrib.auth import views as auth_views
from django.urls import path, reverse_lazy

from .views.account import OrganizationSwitchView
from .views.profile import ProfileView
from .views.team import TeamView

app_name = "bidxchange"

urlpatterns = [
    path("perfil/", ProfileView.as_view(), name="profile"),
    path("equipe/", TeamView.as_view(), name="team"),
    path(
        "organizacao/alternar/",
        OrganizationSwitchView.as_view(),
        name="organization-switch",
    ),
    path(
        "seguranca/senha/",
        auth_views.PasswordChangeView.as_view(
            template_name="bidxchange/account/password_change_form.html",
            success_url=reverse_lazy("bidxchange:password-change-done"),
        ),
        name="password-change",
    ),
    path(
        "seguranca/senha/alterada/",
        auth_views.PasswordChangeDoneView.as_view(
            template_name="bidxchange/account/password_change_done.html"
        ),
        name="password-change-done",
    ),
]
