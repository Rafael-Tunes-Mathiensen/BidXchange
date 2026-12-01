"""Resultados preservados dos relatórios administrativos."""

import uuid

from django.db import models


class AdministrativeReport(models.Model):
    """Recorte agregado salvo explicitamente pela equipe."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    generated_at = models.DateTimeField()
    subject = models.CharField(max_length=16)
    subject_label = models.CharField(max_length=64)
    period_start = models.DateField(null=True, blank=True)
    period_end = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=30, blank=True)
    status_label = models.CharField(max_length=64)
    counts = models.JSONField()

    class Meta:
        ordering = ["-generated_at", "-id"]
        indexes = [models.Index(fields=["-generated_at", "-id"])]

    def __str__(self):
        return self.subject_label

    @property
    def total(self):
        return sum(count for _, count in self.counts)
