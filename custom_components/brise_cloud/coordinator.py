"""BRISE C200 cloud polling, live mode readback, and command coordination."""
from __future__ import annotations

import asyncio
import logging
import time
from datetime import timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, HomeAssistantError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import BriseAuthError, BriseDeviceClient, BriseError
from .air_quality import parse_c200_power_mode, parse_c200_settings
from .const import C200_VID, DEFAULT_POLL, MODE_COMMANDS, NAME
from .filter_life import C200FilterLife, parse_c200_filter_life


class BriseCoordinator(DataUpdateCoordinator[dict]):
    def __init__(self, hass: HomeAssistant, client: BriseDeviceClient, entry: ConfigEntry, *, device_id: str | None = None, device_name: str | None = None, identity_prefix: str | None = None) -> None:
        super().__init__(
            hass, logger=logging.getLogger(__name__), name=NAME,
            update_interval=DEFAULT_POLL, config_entry=entry,
        )
        self.client = client
        self.entry = entry
        self.device_id = device_id or entry.data.get("device_id", "")
        self.device_name = device_name or "BRISE C200"
        self.identity_prefix = identity_prefix or entry.entry_id
        self._last_good_time: float | None = None
        self.stale = False
        self._consecutive_errors = 0
        self.confirmed_vid: str | None = None
        self.last_command_mode: str | None = None
        # Most recent valid mode read from the actual C200 sensor-status frame.
        self.reported_mode: str | None = None
        self.mode_readback_stale = True
        self.last_on_mode = "Auto"
        self.last_selected_mode: str | None = None
        self._command_lock = asyncio.Lock()
        self.filters = BriseFilterCoordinator(hass, self)

    @property
    def detected_vid(self) -> str | None:
        """Trust the most recent device reply over any cached VID."""
        status = self.data
        if isinstance(status, dict):
            reply = status.get("cmdRep")
            if isinstance(reply, dict) and reply.get("VID") is not None:
                return str(reply["VID"])
        return self.confirmed_vid

    @property
    def c200_available(self) -> bool:
        return self.last_update_success and self.detected_vid == C200_VID

    async def async_set_mode(self, mode: str) -> None:
        """Send one cloud command; then publish its assumed fan state.

        Keep the existing BriseClient.set_mode wire protocol unchanged. Never
        change UI state on a rejected cloud command. Serialize UI requests so
        concurrent fan requests cannot put the UI out of order.
        """
        if mode not in MODE_COMMANDS:
            raise HomeAssistantError(f"Ongeldige BRISE-modus: {mode}")
        async with self._command_lock:
            vid = self.detected_vid
            if vid != C200_VID:
                raise HomeAssistantError(
                    "BRISE apparaat is niet bevestigd als C200 (VID 1011)"
                )
            try:
                await self.client.set_mode(mode, reported_vid=vid)
            except (BriseError, ValueError) as err:
                raise HomeAssistantError(f"BRISE-commando mislukt: {err}") from err

            self.last_command_mode = mode
            # Use the accepted command until the next valid device readback.
            # Otherwise the previous polled mode would briefly override it.
            self.reported_mode = None
            self.mode_readback_stale = True
            if mode != "Uit":
                self.last_on_mode = mode
                self.last_selected_mode = mode
            # Publish the assumed fan state after the cloud accepts the command.
            # This does not alter any physical air-quality readings.
            self.async_update_listeners()

        # Preserve v0.8.1 behavior: refresh all air-quality sensors after a
        # successful command. Control state remains assumed after refresh.
        await self.async_request_refresh()

    async def async_reset_filter(self, *, pre_filter: bool) -> None:
        """Reset one filter, then refresh the reported filter life."""
        async with self._command_lock:
            if not self.c200_available or self.stale:
                raise HomeAssistantError("C200-status niet beschikbaar voor filterreset")
            try:
                await self.client.reset_filter(pre_filter=pre_filter)
            except BriseError as err:
                raise HomeAssistantError(f"BRISE-filterreset mislukt: {err}") from err
        await self.filters.async_request_refresh()

    async def async_set_setting(self, setting: str, enabled: bool) -> None:
        """Serialize settings with other writes and refresh reported state."""
        async with self._command_lock:
            settings = parse_c200_settings(self.data)
            if not self.c200_available or self.stale or getattr(settings, setting, None) is None:
                raise HomeAssistantError("C200-instelling kan niet worden uitgelezen")
            try:
                await self.client.set_setting(setting, enabled)
            except BriseError as err:
                raise HomeAssistantError(f"BRISE-instelling wijzigen mislukt: {err}") from err
        await self.async_request_refresh()

    async def _async_update_data(self) -> dict:
        try:
            status = await self.client.get_detail_status()
            cmd_rep = status.get("cmdRep") if isinstance(status, dict) else None
            if isinstance(cmd_rep, dict) and cmd_rep.get("VID") is not None:
                self.confirmed_vid = str(cmd_rep["VID"])
            live_mode = parse_c200_power_mode(status)
            self.mode_readback_stale = live_mode is None
            if live_mode is not None:
                self.reported_mode = live_mode
                if live_mode != "Uit":
                    self.last_on_mode = live_mode
                    self.last_selected_mode = live_mode
            # Keep the last valid readback on short/malformed status replies,
            # but label it stale; never turn a missing field into 'Uit'.
            self._last_good_time = time.monotonic()
            self._consecutive_errors = 0
            self.stale = False
            return status
        except BriseAuthError as err:
            raise ConfigEntryAuthFailed("BRISE-authenticatie mislukt") from err
        except BriseError as err:
            self._consecutive_errors += 1
            # Brief cloud hiccups should not unnecessarily blank live entities.
            # Never mask an authentication failure; expose stale readings.
            if (
                isinstance(self.data, dict)
                and self._last_good_time is not None
                and time.monotonic() - self._last_good_time < 180
                and self._consecutive_errors <= 2
            ):
                self.stale = True
                return self.data
            self.stale = False
            raise UpdateFailed(str(err)) from err


class BriseFilterCoordinator(DataUpdateCoordinator[C200FilterLife]):
    """Poll filter life independently of fan commands and air quality."""

    def __init__(self, hass: HomeAssistant, device: BriseCoordinator) -> None:
        super().__init__(
            hass, logger=logging.getLogger(__name__), name="BRISE filter life",
            update_interval=timedelta(minutes=30), config_entry=device.entry,
        )
        self.device = device

    async def _async_update_data(self) -> C200FilterLife:
        if not self.device.c200_available or self.device.stale:
            return C200FilterLife(None, None)
        try:
            response = await self.device.client.get_filter_status()
        except BriseError as err:
            raise UpdateFailed("BRISE-filterstatus niet beschikbaar") from err
        return parse_c200_filter_life(response)
