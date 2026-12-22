"""App Settings"""

# Django
from django.conf import settings

# VPN group name
VPN_GROUP_NAME = getattr(settings, "WGACCESS_VPN_GROUP_NAME", "vpn_access")
