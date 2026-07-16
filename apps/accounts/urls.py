"""Rotas de autenticação, cadastro e gestão da organização."""

from django.contrib.auth import views as auth_views
from django.urls import path, reverse_lazy

from .views import ProfileView, SignupChoiceView, SignupPreviewView, TeamView

app_name = "accounts"

urlpatterns = [
    path(
        "entrar/",
        auth_views.LoginView.as_view(
            template_name="registration/login.html",
            redirect_authenticated_user=True,
        ),
        name="login",
    ),
    path(
        "sair/",
        auth_views.LogoutView.as_view(next_page=reverse_lazy("core:home")),
        name="logout",
    ),
    path("cadastro/", SignupChoiceView.as_view(), name="signup"),
    path(
        "cadastro/instituicao/",
        SignupPreviewView.as_view(
            extra_context={
                "account_type": "instituição de ensino",
                "account_label": "Instituição",
            }
        ),
        name="signup-institution",
    ),
    path(
        "cadastro/fornecedor/",
        SignupPreviewView.as_view(
            extra_context={
                "account_type": "empresa fornecedora",
                "account_label": "Fornecedor",
            }
        ),
        name="signup-supplier",
    ),
    path(
        "recuperar-senha/",
        auth_views.PasswordResetView.as_view(
            template_name="registration/password_reset_form.html",
            email_template_name="registration/password_reset_email.html",
            subject_template_name="registration/password_reset_subject.txt",
            success_url=reverse_lazy("accounts:password-reset-done"),
        ),
        name="password-reset",
    ),
    path(
        "recuperar-senha/enviado/",
        auth_views.PasswordResetDoneView.as_view(
            template_name="registration/password_reset_done.html"
        ),
        name="password-reset-done",
    ),
    path(
        "redefinir/<uidb64>/<token>/",
        auth_views.PasswordResetConfirmView.as_view(
            template_name="registration/password_reset_confirm.html",
            success_url=reverse_lazy("accounts:password-reset-complete"),
        ),
        name="password-reset-confirm",
    ),
    path(
        "redefinir/concluido/",
        auth_views.PasswordResetCompleteView.as_view(
            template_name="registration/password_reset_complete.html"
        ),
        name="password-reset-complete",
    ),
    path(
        "seguranca/senha/",
        auth_views.PasswordChangeView.as_view(
            template_name="registration/password_change_form.html",
            success_url=reverse_lazy("accounts:password-change-done"),
        ),
        name="password-change",
    ),
    path(
        "seguranca/senha/alterada/",
        auth_views.PasswordChangeDoneView.as_view(
            template_name="registration/password_change_done.html"
        ),
        name="password-change-done",
    ),
    path("perfil/", ProfileView.as_view(), name="profile"),
    path("equipe/", TeamView.as_view(), name="team"),
]
