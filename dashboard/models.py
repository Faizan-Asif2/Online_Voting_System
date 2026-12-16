from django.conf import settings
from django.db import models


class AuditLog(models.Model):
    admin_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name='audit_logs',
    )
    action = models.CharField(max_length=100)
    old_value = models.CharField(max_length=255, blank=True)
    new_value = models.CharField(max_length=255, blank=True)
    reason = models.TextField()
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-timestamp']

    def __str__(self):
        return f'{self.action} at {self.timestamp:%Y-%m-%d %H:%M}'


class IntegrityBlock(models.Model):
    """Append-only hash chain for tamper-evident election event records."""

    sequence = models.PositiveIntegerField(unique=True)
    previous_hash = models.CharField(max_length=64)
    payload_type = models.CharField(max_length=64)
    payload_body = models.TextField()
    block_hash = models.CharField(max_length=64)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['sequence']

    def __str__(self):
        return f'Block #{self.sequence} ({self.payload_type})'