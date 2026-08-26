from django.contrib import admin

# Os módulos registram os modelos das áreas funcionais no mesmo app Django.
from . import admin_chat, admin_proposals, admin_quotes  # noqa: F401,E402
from .models import AuditEvent, Notification, SupportRequest

admin.site.register(Notification)
admin.site.register(SupportRequest)


@admin.register(AuditEvent)
class AuditEventAdmin(admin.ModelAdmin):
    """Preserve a trilha de auditoria: eventos só podem ser consultados."""

    list_display = ("action", "actor", "target_type", "target_id", "created_at")
    list_filter = ("action", "target_type")
    search_fields = ("action", "target_type", "target_id", "actor__email")
    ordering = ("-created_at",)
    readonly_fields = (
        "id",
        "actor",
        "action",
        "target_type",
        "target_id",
        "metadata",
        "ip_address",
        "created_at",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
