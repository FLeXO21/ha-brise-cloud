"""Configure a single BRISE account, automatically including its C200 devices."""
from __future__ import annotations

import logging
from uuid import uuid4

import aiohttp
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.const import CONF_PASSWORD
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import BriseAuthError, BriseClient, BriseError
from .const import (
    CONF_ACCOUNT_ID, CONF_APP_ID, CONF_BASE_URL, CONF_CLIENT_TOKEN,
    CONF_DEVICES, CONF_FORCE_LOGIN, DEFAULT_APP_ID, DOMAIN,
)
from .gsu import BriseDiscoveryError, discover_spu_info

_LOGGER = logging.getLogger(__name__)


class BriseCloudConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """One account config entry; no per-device selection/login."""

    VERSION = 4

    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input is not None:
            account_id = user_input[CONF_ACCOUNT_ID].strip()
            # Do not let a new account entry collide with three pre-existing
            # single-device entries. They already share a connection in v0.9;
            # consolidation must be an explicit, separately backed-up migration.
            existing = self.hass.config_entries.async_entries(DOMAIN)
            if any(
                str(entry.data.get(CONF_ACCOUNT_ID, "")).strip().casefold() == account_id.casefold()
                for entry in existing
            ):
                return self.async_abort(reason="account_already_configured")

            session = async_get_clientsession(self.hass)
            try:
                server_url, _source = await discover_spu_info(session, account_id)
            except BriseDiscoveryError as err:
                _LOGGER.warning("BRISE fase=GSU: %s", err.code)
                errors["base"] = err.code
            else:
                client_token = str(uuid4())
                client = BriseClient(
                    session, base_url=server_url, account_id=account_id,
                    password=user_input[CONF_PASSWORD],
                    app_id=DEFAULT_APP_ID,
                    force_login=user_input.get(CONF_FORCE_LOGIN, True),
                    client_token=client_token,
                    language=self.hass.config.language or "en",
                    time_zone=self.hass.config.time_zone or "UTC",
                )
                try:
                    await client.login()
                    found = await client.get_devices()
                except BriseAuthError:
                    errors["base"] = "invalid_auth"
                except (BriseError, aiohttp.ClientError, TimeoutError):
                    errors["base"] = "cannot_connect"
                else:
                    if not found:
                        errors["base"] = "no_devices"
                    else:
                        unique = f"account:{account_id.casefold()}"
                        await self.async_set_unique_id(unique)
                        self._abort_if_unique_id_configured()
                        return self.async_create_entry(
                            title="BRISE Cloud",
                            data={
                                CONF_ACCOUNT_ID: account_id,
                                CONF_PASSWORD: user_input[CONF_PASSWORD],
                                CONF_BASE_URL: server_url,
                                CONF_CLIENT_TOKEN: client_token,
                                CONF_APP_ID: DEFAULT_APP_ID,
                                CONF_FORCE_LOGIN: user_input.get(CONF_FORCE_LOGIN, True),
                                CONF_DEVICES: found,
                            },
                        )
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({
                vol.Required(CONF_ACCOUNT_ID): str,
                vol.Required(CONF_PASSWORD): str,
                vol.Optional(CONF_FORCE_LOGIN, default=True): bool,
            }),
            errors=errors,
        )
