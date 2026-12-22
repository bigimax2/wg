"""Hook into Alliance Auth / Django"""

# Django
from django.utils.translation import gettext_lazy as _
from django.contrib.auth.models import Group

# Alliance Auth
from allianceauth import hooks
from allianceauth.services.hooks import MenuItemHook, UrlHook

# Local
from wgaccess import urls
from wgaccess.app_settings import VPN_GROUP_NAME


class VpnMenuItem(MenuItemHook):
    """Menu item — only shown if user is in the VPN group."""

    def __init__(self):
        MenuItemHook.__init__(
            self,
            _("WireGuard VPN"),
            "fas fa-shield-alt fa-fw",
            "wgaccess:dashboard",
            navactive=["wgaccess:"],
        )

    def render(self, request):
        """Render the menu item"""

        if request.user.has_perm("wgaccess.basic_access"):
            return MenuItemHook.render(self, request)

        return ""


@hooks.register("menu_item_hook")
def register_menu():
    return VpnMenuItem()


@hooks.register("url_hook")
def register_urls():
    return UrlHook(urls, "wgaccess", r"^wgaccess/")
