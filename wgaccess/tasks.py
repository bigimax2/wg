"""App Tasks — Celery periodic sync for VPN membership."""

import logging
from datetime import timedelta

# Django
from django.contrib.auth.models import Group

# Third Party
from celery import shared_task

# Local
from wgaccess.models import WgClient
from wgaccess.app_settings import VPN_GROUP_NAME
from wg_easy_client import WgEasyError

logger = logging.getLogger(__name__)


@shared_task(name="wgaccess.sync_vpn_members")
def sync_vpn_members():
    """
    Periodic task that synchronises Django group membership with wg-easy clients.

    1. Get all users in the VPN group.
    2. For each user in the group without a wg-easy client → create one.
    3. For each WgClient with a client_id → if user is NOT in group, delete
       the client from wg-easy and clear client_id.
    """
    try:
        vpn_group = Group.objects.get(name=VPN_GROUP_NAME)
    except Group.DoesNotExist:
        logger.error(
            "VPN group '%s' does not exist. Create it in Django admin.",
            VPN_GROUP_NAME,
        )
        return

    # Users currently in the VPN group
    vpn_user_ids = set(vpn_group.user_ids.all())

    # --- Phase 1: Add clients for users in group who don't have one ---
    for user_id in vpn_user_ids:
        wg_client, created = WgClient.objects.get_or_create(
            user_id=user_id,
            defaults={"client_name": f"user_{user_id}"},
        )

        if created and not wg_client.client_id:
            _create_wg_client(wg_client)

    # --- Phase 2: Remove clients for users who left the group ---
    all_wg_clients = WgClient.objects.filter(client_id__isnull=False)
    for wg_client in all_wg_clients:
        if wg_client.user_id not in vpn_user_ids:
            _remove_wg_client(wg_client)


def _create_wg_client(wg_client: WgClient):
    """Create a WireGuard client in wg-easy and store the ID."""
    from wgaccess.wg.service import get_wg_client

    try:
        wg = get_wg_client()
        client_data = wg.create_client(wg_client.client_name)
        wg_client.client_id = client_data["id"]
        wg_client.client_name = client_data.get("name", wg_client.client_name)
        wg_client.save()
        logger.info(
            "Created wg-easy client %s for user %s",
            wg_client.client_id,
            wg_client.user.username,
        )
    except WgEasyError as e:
        logger.error("Failed to create wg-easy client for user %s: %s",
                      wg_client.user.username, e)
    except Exception as e:
        logger.error("Unexpected error creating wg-easy client for user %s: %s",
                      wg_client.user.username, e)


def _remove_wg_client(wg_client: WgClient):
    """Remove a WireGuard client from wg-easy and clear the ID."""
    from wgaccess.wg.service import get_wg_client

    try:
        wg = get_wg_client()
        wg.delete_client(wg_client.client_id)
        wg_client.client_id = None
        wg_client.save()
        logger.info(
            "Removed wg-easy client %s for user %s",
            wg_client.client_id,
            wg_client.user.username,
        )
    except WgEasyError as e:
        logger.error(
            "Failed to remove wg-easy client %s for user %s: %s",
            wg_client.client_id,
            wg_client.user.username,
            e,
        )
    except Exception as e:
        logger.error(
            "Unexpected error removing wg-easy client %s for user %s: %s",
            wg_client.client_id,
            wg_client.user.username,
            e,
        )
