"""App Configuration"""

# Django
from django.apps import AppConfig

# AA Example App
from wgaccess import __version__


class ExampleConfig(AppConfig):
    """App Config"""

    name = "wgaccess"
    label = "wgaccess"
    verbose_name = f"WGaccess v{__version__}"
