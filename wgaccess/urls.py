"""App URLs"""

# Django
from django.urls import path

# Local
from wgaccess import views

app_name: str = "wgaccess"

urlpatterns = [
    path("", views.vpn_dashboard, name="dashboard"),
    path("download/", views.download_config, name="download"),
    path("qr/", views.get_qr_code, name="qr"),
]
