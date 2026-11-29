"""BRISE Cloud: one account session can serve multiple C200 devices.

Legacy one-device config entries remain supported and share the same session
for an identical account/server. This is deliberately non-destructive: no
config entries, unique IDs or user-defined entity names are auto-deleted.
"""
from __future__ import annotations

import asyncio
from dataclasses import dataclass
from uuid import uuid4

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryNotReady
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import BriseAuthError, BriseClient, BriseDeviceClient, BriseError
from .const import (
    CONF_ACCOUNT_ID, CONF_APP_ID, CONF_BASE_URL, CONF_CLIENT_TOKEN,
    CONF_DEVICE_ID, CONF_DEVICE_KEY, CONF_DEVICES, CONF_FORCE_LOGIN,
    CONF_OAUTH_TOKEN, CONF_OAUTH_TYPE, CONF_VPC, DEFAULT_APP_ID, DOMAIN,
)
from .coordinator import BriseCoordinator

PLATFORMS = [Platform.SENSOR, Platform.FAN, Platform.BINARY_SENSOR, Platform.BUTTON, Platform.SWITCH]


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    """Register the bundled BRISE dashboard card once per Home Assistant boot.

    Dashboard placement remains user-controlled; this only makes the card
    available, not an invasive change to existing Lovelace dashboards.
    """
    from .frontend import async_register_brise_card

    await async_register_brise_card(hass)
    return True


@dataclass
class SharedConnection:
    client: BriseClient
    owners: set[str]


@dataclass
class BriseRuntime:
    coordinators: list[BriseCoordinator]
    connection_key: str


def _connection_key(entry: ConfigEntry) -> str:
    return f"{entry.data[CONF_ACCOUNT_ID].strip().casefold()}|{entry.data[CONF_BASE_URL].lower()}"


def _acquire_account(hass: HomeAssistant, entry: ConfigEntry) -> tuple[str, BriseClient]:
    """All entries for the same account share authentication and task counter."""
    accounts: dict[str, SharedConnection] = hass.data.setdefault(DOMAIN, {}).setdefault("accounts", {})
    key = _connection_key(entry)
    existing = accounts.get(key)
    if existing:
        existing.owners.add(entry.entry_id)
        return key, existing.client

    client = BriseClient(
        async_get_clientsession(hass),
        base_url=entry.data[CONF_BASE_URL],
        account_id=entry.data[CONF_ACCOUNT_ID],
        password=entry.data["password"],
        app_id=entry.data.get(CONF_APP_ID, DEFAULT_APP_ID),
        oauth_type=entry.data.get(CONF_OAUTH_TYPE),
        oauth_token=entry.data.get(CONF_OAUTH_TOKEN, ""),
        vpc=entry.data.get(CONF_VPC, "BRS"),
        force_login=entry.data.get(CONF_FORCE_LOGIN, True),
        client_token=entry.data.get(CONF_CLIENT_TOKEN) or str(uuid4()),
        language=hass.config.language or "en",
        time_zone=hass.config.time_zone or "UTC",
    )
    accounts[key] = SharedConnection(client=client, owners={entry.entry_id})
    return key, client


def _release_account(hass: HomeAssistant, entry: ConfigEntry, key: str) -> None:
    accounts = hass.data.get(DOMAIN, {}).get("accounts", {})
    connection = accounts.get(key)
    if connection:
        connection.owners.discard(entry.entry_id)
        if not connection.owners:
            accounts.pop(key, None)


def _device_definitions(entry: ConfigEntry) -> list[dict[str, str]]:
    """Read a new account entry or a legacy single-device entry."""
    if CONF_DEVICES in entry.data:
        raw = entry.data[CONF_DEVICES]
        return [dict(item) for item in raw if isinstance(item, dict)] if isinstance(raw, list) else []
    return [{
        "id": entry.data[CONF_DEVICE_ID],
        "deviceKey": entry.data[CONF_DEVICE_KEY],
        "nickName": entry.title,
        "legacy_entry_id": entry.entry_id,
    }]


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Keep legacy per-device entries and their entity IDs across v3 -> v4.

    This migration changes only the schema version. Converting three entries
    into one automatically would risk removing user-assigned entity IDs and
    dashboards; a separate opt-in migration is required for that operation.
    """
    if entry.version > 4:
        return False
    if entry.version < 4:
        hass.config_entries.async_update_entry(entry, version=4)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Configure every C200 device attached to this account entry."""
    key, account = _acquire_account(hass, entry)
    try:
        definitions = _device_definitions(entry)
        if CONF_DEVICES in entry.data:
            # Refresh the device inventory at startup, but fall back to the
            # stored inventory when the cloud is temporarily unavailable.
            try:
                discovered = await account.get_devices()
            except BriseAuthError as err:
                raise ConfigEntryAuthFailed("BRISE-accountlogin geweigerd") from err
            except BriseError:
                discovered = []
            if discovered:
                # Merge instead of replacing: a temporary partial vendor list
                # must never make an already configured unit disappear.
                devices_by_id = {
                    str(item["id"]): item for item in definitions
                    if item.get("id") and item.get("deviceKey")
                }
                for item in discovered:
                    devices_by_id[str(item["id"])] = item
                definitions = list(devices_by_id.values())
                if definitions != entry.data[CONF_DEVICES]:
                    hass.config_entries.async_update_entry(
                        entry, data={**entry.data, CONF_DEVICES: definitions}
                    )

        if not definitions:
            raise ConfigEntryNotReady("Geen BRISE-apparaten beschikbaar")
        coordinators = []
        for item in definitions:
            record_id = str(item.get("id") or "").strip()
            device_key = str(item.get("deviceKey") or "").strip()
            if not record_id or not device_key:
                continue
            model = str(item.get("modelName") or "").upper()
            if model and "C200" not in model:
                # This integration is only verified for the C200; other
                # product families have different status/command formats.
                continue
            device = BriseDeviceClient(account, record_id, device_key)
            prefix = str(item.get("legacy_entry_id") or f"{entry.entry_id}_{record_id}")
            name = str(item.get("nickName") or item.get("modelName") or "BRISE C200")
            coordinators.append(
                BriseCoordinator(
                    hass, device, entry, device_id=record_id,
                    device_name=name, identity_prefix=prefix,
                )
            )
        if not coordinators:
            raise ConfigEntryNotReady("Geen ondersteunde BRISE-apparaten in configuratie")

        results = await asyncio.gather(
            *(coordinator.async_config_entry_first_refresh() for coordinator in coordinators),
            return_exceptions=True,
        )
        if not any(result is None for result in results):
            auth_failure = next((err for err in results if isinstance(err, ConfigEntryAuthFailed)), None)
            if auth_failure:
                raise auth_failure
            raise ConfigEntryNotReady("BRISE-cloud tijdelijk niet beschikbaar")

        entry.runtime_data = BriseRuntime(coordinators=coordinators, connection_key=key)
        await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
        _remove_legacy_controls(hass, entry)
        return True
    except BaseException:
        _release_account(hass, entry, key)
        raise


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        runtime = entry.runtime_data
        if isinstance(runtime, BriseRuntime):
            _release_account(hass, entry, runtime.connection_key)
    return unloaded


def _remove_legacy_controls(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Remove only obsolete buttons/selects for this specific old config entry."""
    from homeassistant.helpers import entity_registry as er

    registry = er.async_get(hass)
    old = [("button", f"brise_{entry.entry_id}_{mode}") for mode in ("uit", "auto", "eco", "turbo", "brise")]
    old.append(("select", f"brise_{entry.entry_id}_mode_select"))
    for platform, unique_id in old:
        entity_id = registry.async_get_entity_id(platform, DOMAIN, unique_id)
        if entity_id is not None:
            entity = registry.async_get(entity_id)
            if entity is not None and entity.config_entry_id == entry.entry_id:
                registry.async_remove(entity_id)
