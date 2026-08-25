"""Valores de configuração seguros para uso em templates."""

from django.conf import settings


def feature_flags(request):
    """Exponha somente flags públicas de interface."""

    return {"ENABLE_REALTIME": settings.ENABLE_REALTIME}
