"""
App Models
WireGuard client mapping for Django users.
"""

# Django
from django.conf import settings
from django.db import models


class WgClient(models.Model):
    """Maps a Django user to a WireGuard client in wg-easy."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="wg_client",
    )
    client_id = models.IntegerField(
        null=True,
        blank=True,
        help_text="Client ID in wg-easy (null = not yet created)",
    )
    client_name = models.CharField(
        max_length=64,
        blank=True,
        default="",
        help_text="Client name in wg-easy (usually username)",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        permissions = (
            ("vpn_access", "Can access VPN"),
        )

    def __str__(self):
        return f"{self.user.get_full_name() or self.user.username} (wg: {self.client_id})"
