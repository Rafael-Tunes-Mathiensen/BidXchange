"""Bases abstratas compartilhadas pelos modelos de domínio."""

import uuid

from django.db import models


class UUIDTimeStampedModel(models.Model):
    """Base abstrata com identificador público e trilha temporal."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True
