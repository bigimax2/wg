"""wg-easy v14 API client."""

import os
import logging
from functools import lru_cache

import requests

logger = logging.getLogger(__name__)


class WgEasyError(Exception):
    """Exception for wg-easy API errors."""

    def __init__(self, status, message):
        self.status = status
        super().__init__(f"wg-easy API [{status}]: {message}")


class WgEasyClient:
    """Client for wg-easy v14 REST API (session cookie auth)."""

    def __init__(self, base_url, password, timeout=15):
        self.base = base_url.rstrip("/")
        self.password = password
        self.timeout = timeout
        self.session = requests.Session()

    # ---------- internal ----------

    def _logged_in(self):
        try:
            r = self.session.get(
                f"{self.base}/api/session", timeout=self.timeout
            )
            return r.status_code == 200 and r.json().get("authenticated") is True
        except Exception:
            return False

    def _ensure_auth(self):
        if not self._logged_in():
            r = self.session.post(
                f"{self.base}/api/session",
                json={"password": self.password},
                timeout=self.timeout,
            )
            if r.status_code != 200:
                raise WgEasyError(r.status_code, "Не удалось авторизоваться")

    def _request(self, method, path, **kwargs):
        self._ensure_auth()
        r = self.session.request(
            method, f"{self.base}{path}", timeout=self.timeout, **kwargs
        )
        if r.status_code >= 400:
            raise WgEasyError(r.status_code, r.text[:300])
        return r

    def _json(self, method, path, **kwargs):
        return self._request(method, path, **kwargs).json()

    # ---------- session ----------

    def login(self):
        """Force re-login."""
        self.session = requests.Session()
        self._ensure_auth()

    def logout(self):
        return self._json("DELETE", "/api/session")

    def session_status(self):
        return self._json("GET", "/api/session")

    # ---------- clients ----------

    def list_clients(self):
        return self._json("GET", "/api/wireguard/client")

    def create_client(self, name):
        return self._json("POST", "/api/wireguard/client", json={"name": name})

    def get_client(self, client_id):
        return self._json("GET", f"/api/wireguard/client/{client_id}")

    def get_config(self, client_id):
        """Return .conf file as text."""
        return self._request(
            "GET", f"/api/wireguard/client/{client_id}/configuration"
        ).text

    def get_qr_svg(self, client_id):
        """Return QR code as SVG bytes."""
        return self._request(
            "GET", f"/api/wireguard/client/{client_id}/qrcode.svg"
        ).content

    def one_time_link(self, client_id):
        return self._json(
            "POST", f"/api/wireguard/client/{client_id}/oneTimeLink"
        )

    def enable_client(self, client_id):
        return self._json(
            "POST", f"/api/wireguard/client/{client_id}/enable"
        )

    def disable_client(self, client_id):
        return self._json(
            "POST", f"/api/wireguard/client/{client_id}/disable"
        )

    def rename_client(self, client_id, name):
        return self._json(
            "POST",
            f"/api/wireguard/client/{client_id}/updateName",
            json={"name": name},
        )

    def set_address(self, client_id, address):
        return self._json(
            "POST",
            f"/api/wireguard/client/{client_id}/updateAddress",
            json={"address": address},
        )

    def delete_client(self, client_id):
        try:
            return self._json("DELETE", f"/api/wireguard/client/{client_id}")
        except WgEasyError as e:
            if e.status == 404:
                # Fallback for older builds
                return self._json(
                    "POST", f"/api/wireguard/client/{client_id}/delete"
                )
            raise

    # ---------- convenience ----------

    def stats(self):
        """List clients in human-readable form."""
        rows = []
        for c in self.list_clients():
            rows.append(
                {
                    "id": c["id"],
                    "name": c["name"],
                    "enabled": c["enabled"],
                    "online": c.get("latestHandshakeAt") is not None,
                    "rx_gb": round((c.get("trafficRx") or 0) / 1024**3, 2),
                    "tx_gb": round((c.get("trafficTx") or 0) / 1024**3, 2),
                }
            )
        return rows
