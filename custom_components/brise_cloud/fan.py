"""One Home Assistant fan entity for BRISE C200 power and preset modes.

The modes use the cloud protocol confirmed against the user's Android app.
Power and preset state are *assumed* from accepted HA commands until a
reliable status readback is decoded. All changes share the coordinator's
serialized command queue and are never committed after a cloud error.
"""
from __future__ import annotations

from typing import Any

from homeassistant.components.fan import FanEntity, FanEntityFeature
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import CONF_DEVICE_ID, DOMAIN

PRESETS = ("Auto", "Eco", "Turbo", "BRISE")


async def async_setup_entry(hass, entry, async_add_entities) -> None:
    """Expose only the existing fan entity, preserving its unique ID."""
    async_add_entities([BriseC200Fan(coordinator) for coordinator in entry.runtime_data.coordinators])


class BriseC200Fan(CoordinatorEntity, FanEntity):
    """Power toggle and C200 operating presets as a single fan entity."""

    _attr_name = "Luchtreiniger"
    _attr_icon = "mdi:air-purifier"
    _attr_supported_features = (
        FanEntityFeature.TURN_ON
        | FanEntityFeature.TURN_OFF
        | FanEntityFeature.PRESET_MODE
    )
    _attr_preset_modes = list(PRESETS)
    _attr_assumed_state = True

    def __init__(self, coordinator: Any) -> None:
        super().__init__(coordinator)
        # Keep the same registry entity and existing fan.* automations.
        self._attr_unique_id = f"brise_{coordinator.identity_prefix}_fan"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, coordinator.device_id)},
            name=coordinator.device_name,
            manufacturer="BRISE / Aether Services",
            model="C200",
        )

    @property
    def available(self) -> bool:
        return super().available and self.coordinator.c200_available

    @property
    def is_on(self) -> bool:
        """Default to OFF until HA successfully sends a mode command.

        No validated C200 power/mode readback exists yet. After a Home
        Assistant restart, the previous command is unknown: report OFF as
        an *assumption*, rather than returning None (which Home Assistant
        renders as an unhelpful `unknown` state). The entity continues to
        advertise assumed_state=True. Do not infer power from isOnline.
        """
        return self.coordinator.last_command_mode not in (None, "Uit")

    @property
    def preset_mode(self) -> str | None:
        mode = self.coordinator.last_command_mode
        return mode if mode in PRESETS else None

    @property
    def extra_state_attributes(self) -> dict[str, str]:
        source = (
            "opstartaanname: uit"
            if self.coordinator.last_command_mode is None
            else "laatste geaccepteerde Home Assistant-commando"
        )
        return {
            "modusbron": source,
            "statusbetrouwbaarheid": "aangenomen; geen geverifieerde C200-modusterugmelding",
        }

    async def async_turn_on(
        self,
        percentage: int | None = None,
        preset_mode: str | None = None,
        **kwargs: Any,
    ) -> None:
        if percentage is not None:
            raise HomeAssistantError(
                "BRISE C200 ondersteunt geen procentuele snelheidsregeling"
            )
        if preset_mode is not None and preset_mode not in PRESETS:
            raise HomeAssistantError(f"Ongeldige BRISE-voorkeursmodus: {preset_mode}")
        await self.coordinator.async_set_mode(
            preset_mode if preset_mode is not None else self.coordinator.last_on_mode
        )

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.coordinator.async_set_mode("Uit")

    async def async_set_preset_mode(self, preset_mode: str) -> None:
        if preset_mode not in PRESETS:
            raise HomeAssistantError(f"Ongeldige BRISE-voorkeursmodus: {preset_mode}")
        await self.coordinator.async_set_mode(preset_mode)
