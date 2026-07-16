from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import Organization, OrganizationMembership, User


@admin.register(User)
class BidXchangeUserAdmin(UserAdmin):
    """Administracao do modelo de usuario do projeto."""

    list_display = ("username", "email", "account_type", "is_staff", "is_active")
    list_filter = ("account_type", "is_staff", "is_superuser", "is_active")
    fieldsets = UserAdmin.fieldsets + (("BidXchange", {"fields": ("account_type",)}),)
    add_fieldsets = UserAdmin.add_fieldsets + (
        ("BidXchange", {"fields": ("email", "account_type")}),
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
    search_fields = ("user__username", "user__email", "organization__legal_name")
