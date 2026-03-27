from django.conf import settings
from django.db import models


class PlatformConnection(models.Model):
    """A connected platform account."""

    PLATFORM_CHOICES = [
        ("youtube", "YouTube"),
        ("linkedin", "LinkedIn"),
        ("twitter", "Twitter / X"),
        ("instagram", "Instagram"),
        ("tiktok", "TikTok"),
        ("facebook", "Facebook"),
    ]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    platform = models.CharField(max_length=20, choices=PLATFORM_CHOICES)
    account_name = models.CharField(max_length=200, blank=True)
    account_id = models.CharField(max_length=200, blank=True)
    platform_user_id = models.CharField(max_length=200, blank=True)
    secret_ref_id = models.CharField(max_length=64, blank=True)
    is_active = models.BooleanField(default=True)
    connected_at = models.DateTimeField(auto_now_add=True)
    token_expires_at = models.DateTimeField(null=True, blank=True)
    last_sync_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "integrations_platform_connection"
        unique_together = [("user", "platform")]

    def __str__(self):
        return f"{self.user.username} - {self.get_platform_display()} ({self.account_name})"
