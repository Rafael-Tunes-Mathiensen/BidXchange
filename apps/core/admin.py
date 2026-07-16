from django.contrib import admin

from .models import AuditEvent, Notification, SupportRequest

admin.site.register(Notification)
admin.site.register(SupportRequest)
admin.site.register(AuditEvent)
