"""Decorators for wgaccess views."""

# Django
from django.contrib.auth.models import Group
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404

# Local
from wgaccess.app_settings import VPN_GROUP_NAME
from wgaccess.models import WgClient


def vpn_group_required(view_func):
    """
    Decorator that checks user is in the VPN group.
    Wraps the view so it receives user and wg_client as args.
    """
    def wrapper(request, *args, **kwargs):
        user = request.user

        try:
            vpn_group = Group.objects.get(name=VPN_GROUP_NAME)
        except Group.DoesNotExist:
            return HttpResponseForbidden("VPN group not configured")

        if not user.groups.filter(id=vpn_group.id).exists():
            return HttpResponseForbidden("Access denied")

        wg_client, _ = WgClient.objects.get_or_create(user=user)

        return view_func(request, user=user, wg_client=wg_client, *args, **kwargs)

    return wrapper
