"""Home Assistant controls for resetting C200 filter life."""
from homeassistant.components.button import ButtonEntity, ButtonEntityDescription
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .entity import device_info

RESET_BUTTONS = (
    ButtonEntityDescription(key="reset_pre_filter", name="Voorfilter resetten", icon="mdi:air-filter"),
    ButtonEntityDescription(key="reset_main_filter", name="Hoofdfilter resetten", icon="mdi:air-filter"),
)


async def async_setup_entry(hass, entry, async_add_entities) -> None:
    async_add_entities([
        BriseFilterResetButton(coordinator, description)
        for coordinator in entry.runtime_data.coordinators
        for description in RESET_BUTTONS
    ])


class BriseFilterResetButton(CoordinatorEntity, ButtonEntity):
    _attr_has_entity_name = True
    _attr_entity_category = EntityCategory.CONFIG
    entity_description: ButtonEntityDescription

    def __init__(self, coordinator, description):
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"brise_{coordinator.identity_prefix}_{description.key}"
        self._attr_device_info = device_info(coordinator)

    @property
    def available(self) -> bool:
        return self.coordinator.c200_available and not self.coordinator.stale

    async def async_press(self) -> None:
        await self.coordinator.async_reset_filter(
            pre_filter=self.entity_description.key == "reset_pre_filter",
        )
