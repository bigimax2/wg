"""wg-easy service — lazy-loaded client."""

import os
import logging

from functools import lru_cache

from wg_easy_client import WgEasyClient

logger = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def get_wg_client():
    """Return a lazily-cached WgEasyClient instance."""
    return WgEasyClient(
        base_url=os.environ.get("WG_EASY_URL", "http://127.0.0.1:51821"),
        password=os.environ["WG_EASY_PASSWORD"],
    )
