from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .forms import AdminUserChangeForm, AdminUserCreationForm
from .models import (
    EmailVerificationToken,
    Organization,
    OrganizationEmailVerificationToken,
    OrganizationMembership,
    TeamInvitation,
    User,
)


@admin.register(User)
class BidXchangeUserAdmin(UserAdmin):
    """Administracao do modelo de usuario do projeto."""

    form = AdminUserChangeForm
    add_form = AdminUserCreationForm
    list_display = (
        "email",
        "full_name",
        "email_verified_at",
        "is_staff",
        "is_active",
    )
    list_filter = ("is_staff", "is_superuser", "is_active")
    ordering = ("email",)
    search_fields = ("email", "full_name")
    fieldsets = (
        (None, {"fields": ("email", "password")}),
        (
            "Dados pessoais",
            {"fields": ("full_name", "email_verified_at")},
        ),
        (
            "Permissoes",
            {
                "fields": (
                    "is_active",
                    "is_staff",
                    "is_superuser",
                    "groups",
                    "user_permissions",
                )
            },
        ),
        ("Datas importantes", {"fields": ("last_login", "date_joined")}),
    )
    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": (
                    "email",
                    "full_name",
                    "password1",
                    "password2",
                ),
            },
        ),
    )


@admin.register(Organization)
class OrganizationAdmin(admin.ModelAdmin):
    list_display = ("legal_name", "cnpj", "kind", "is_verified", "is_active")
    list_filter = ("kind", "is_verified", "is_active")
    search_fields = ("legal_name", "trade_name", "cnpj", "email")


@admin.register(OrganizationMembership)
class OrganizationMembershipAdmin(admin.ModelAdmin):
    list_display = ("user", "organization", "role", "is_active")
    list_filter = ("role", "is_active")
    search_fields = ("user__full_name", "user__email", "organization__legal_name")


@admin.register(TeamInvitation)
class TeamInvitationAdmin(admin.ModelAdmin):
    list_display = (
        "email",
        "organization",
        "role",
        "sent_at",
        "expires_at",
        "accepted_at",
        "revoked_at",
    )
    list_filter = ("role", "accepted_at", "revoked_at")
    search_fields = ("email", "organization__legal_name")
    readonly_fields = ("token_hash", "sent_at", "accepted_at", "revoked_at")


@admin.register(EmailVerificationToken)
class EmailVerificationTokenAdmin(admin.ModelAdmin):
    list_display = ("user", "created_at", "expires_at", "used_at")
    search_fields = ("user__email",)
    readonly_fields = ("token_hash", "created_at", "updated_at")


@admin.register(OrganizationEmailVerificationToken)
class OrganizationEmailVerificationTokenAdmin(admin.ModelAdmin):
    list_display = (
        "organization",
        "email",
        "requested_by",
        "created_at",
        "expires_at",
        "used_at",
    )
    search_fields = ("organization__legal_name", "email", "requested_by__email")
    readonly_fields = ("token_hash", "created_at", "updated_at")
