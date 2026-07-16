from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User


@admin.register(User)
class BidXchangeUserAdmin(UserAdmin):
    """Administração do modelo de usuário do projeto."""
