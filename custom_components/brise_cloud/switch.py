"""Switch the C200 beeper and LEDs from Home Assistant."""
from homeassistant.components.switch import SwitchEntity, SwitchEntityDescription
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .air_quality import parse_c200_settings
from .entity import device_info

SETTINGS = (
    SwitchEntityDescription(key="beep", name="Pieptoon", icon="mdi:volume-high"),
    SwitchEntityDescription(key="led", name="Ledverlichting", icon="mdi:led-on"),
)


async def async_setup_entry(hass, entry, async_add_entities) -> None:
    async_add_entities([
        BriseSettingSwitch(coordinator, description)
        for coordinator in entry.runtime_data.coordinators
        for description in SETTINGS
    ])


class BriseSettingSwitch(CoordinatorEntity, SwitchEntity):
    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.CONFIG
    entity_description: SwitchEntityDescription

    def __init__(self, coordinator, description):
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"brise_{coordinator.identity_prefix}_{description.key}_switch"
        self._attr_device_info = device_info(coordinator)

    @property
    def available(self) -> bool:
        return (
            self.coordinator.c200_available
            and not self.coordinator.stale
            and self.coordinator.client.command_device_id is not None
            and self.is_on is not None
        )

    @property
    def is_on(self) -> bool | None:
        settings = parse_c200_settings(self.coordinator.data)
        return getattr(settings, self.entity_description.key) if settings is not None else None

    async def async_turn_on(self, **kwargs) -> None:
        await self.coordinator.async_set_setting(self.entity_description.key, True)

    async def async_turn_off(self, **kwargs) -> None:
        await self.coordinator.async_set_setting(self.entity_description.key, False)
