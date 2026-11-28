"""One Home Assistant fan entity for BRISE C200 power and preset modes.

Modes are read back from byte 23 of the normal C200 cloud-status frame,
following the original Android app's MyApp$c.Z()/C() decoder. Commands are
serialized and used as a fallback until the next valid status reply.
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

    _attr_name = "AirCleaner"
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
    def _effective_mode(self) -> str | None:
        live_mode = getattr(self.coordinator, "reported_mode", None)
        return live_mode if live_mode is not None else self.coordinator.last_command_mode

    @property
    def assumed_state(self) -> bool:
        """Report genuine readback as confirmed; a fallback as assumed."""
        return (
            getattr(self.coordinator, "reported_mode", None) is None
            or getattr(self.coordinator, "stale", False)
            or getattr(self.coordinator, "mode_readback_stale", False)
        )

    @property
    def is_on(self) -> bool:
        """Use device readback; assume off only without any valid readback."""
        return self._effective_mode not in (None, "Uit")

    @property
    def preset_mode(self) -> str | None:
        mode = self._effective_mode
        return mode if mode in PRESETS else None

    @property
    def extra_state_attributes(self) -> dict[str, str]:
        if getattr(self.coordinator, "reported_mode", None) is not None:
            source = "C200 cloudstatus (cmdRep.CW)"
            reliability = "uitgelezen" if not self.assumed_state else "laatste meting; tijdelijk verouderd"
        elif self.coordinator.last_command_mode is None:
            source = "opstartaanname: uit"
            reliability = "aangenomen; wacht op geldige C200-status"
        else:
            source = "laatste geaccepteerde Home Assistant-commando"
            reliability = "aangenomen; wacht op geldige C200-status"
        return {"modusbron": source, "statusbetrouwbaarheid": reliability}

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
