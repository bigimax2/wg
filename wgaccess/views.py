"""App Views — VPN dashboard and config download."""

import logging

# Django
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import render

# Local
from wgaccess.decorators import vpn_group_required


logger = logging.getLogger(__name__)


@login_required
@vpn_group_required
def vpn_dashboard(request, user, wg_client):
    """VPN dashboard — shows download button and QR code."""
    context = {"wg_client": wg_client}
    return render(request, "wgaccess/dashboard.html", context)


@login_required
@vpn_group_required
def download_config(request, user, wg_client):
    """Download the WireGuard .conf file."""
    if not wg_client.client_id:
        return HttpResponse(
            "Your VPN client is not yet provisioned. "
            "Please contact an administrator.",
            status=404,
        )

    try:
        from wgaccess.wg.service import get_wg_client

        wg = get_wg_client()
        config_text = wg.get_config(wg_client.client_id)
    except Exception as e:
        logger.error("Failed to fetch config for user %s: %s", user.username, e)
        return HttpResponse("Failed to fetch configuration", status=500)

    response = HttpResponse(config_text, content_type="text/plain")
    response["Content-Disposition"] = f'attachment; filename="{user.username}.conf"'
    return response


@login_required
@vpn_group_required
def get_qr_code(request, user, wg_client):
    """Get QR code (SVG) for the user's wg-easy client."""
    if not wg_client.client_id:
        return HttpResponse("Client not provisioned", status=404)

    try:
        from wgaccess.wg.service import get_wg_client

        wg = get_wg_client()
        svg_data = wg.get_qr_svg(wg_client.client_id)
    except Exception as e:
        logger.error("Failed to fetch QR for user %s: %s", user.username, e)
        return HttpResponse("Failed to fetch QR code", status=500)

    response = HttpResponse(svg_data, content_type="image/svg+xml")
    response["Content-Disposition"] = f'inline; filename="{user.username}_qr.svg"'
    return response
