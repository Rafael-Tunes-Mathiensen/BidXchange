from django.apps import AppConfig


class CoreConfig(AppConfig):
    """Configuração da aplicação base."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.core"
    verbose_name = "Núcleo"
