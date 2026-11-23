"""Expose the bundled BRISE C200 Lovelace card through Home Assistant.

The card is registered as a single frontend JavaScript module. It can discover
all paired C200s or resolve sensors for one selected fan entity using the HA
frontend's entity/device registries. No extra HACS frontend dependency needed.
"""
from __future__ import annotations

from pathlib import Path

from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.core import HomeAssistant

CARD_PATH = "/brise_cloud/brise-c200-card.js"
CARD_URL = f"{CARD_PATH}?v=0.10.3"


async def async_register_brise_card(hass: HomeAssistant) -> None:
    """Register one HTTP resource and load it with the frontend at startup."""
    await hass.http.async_register_static_paths([
        StaticPathConfig(
            CARD_PATH,
            str(Path(__file__).parent / "brise-c200-card.js"),
            cache_headers=False,
        )
    ])
    add_extra_js_url(hass, CARD_URL)
