"""Read-only C200 settings from the regular device poll."""
from homeassistant.components.binary_sensor import BinarySensorEntity, BinarySensorEntityDescription
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .air_quality import parse_c200_settings
from .entity import device_info

SETTINGS = (
    BinarySensorEntityDescription(key="child_lock", name="Kinderslot", icon="mdi:lock"),
    BinarySensorEntityDescription(key="beep", name="Pieptoon", icon="mdi:volume-high"),
)


async def async_setup_entry(hass, entry, async_add_entities) -> None:
    async_add_entities([
        BriseSettingSensor(coordinator, description)
        for coordinator in entry.runtime_data.coordinators
        for description in SETTINGS
    ])


class BriseSettingSensor(CoordinatorEntity, BinarySensorEntity):
    _attr_has_entity_name = True
    entity_description: BinarySensorEntityDescription

    def __init__(self, coordinator, description):
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"brise_{coordinator.identity_prefix}_{description.key}"
        self._attr_device_info = device_info(coordinator)

    @property
    def available(self) -> bool:
        return super().available and self.is_on is not None

    @property
    def is_on(self) -> bool | None:
        settings = parse_c200_settings(self.coordinator.data)
        return getattr(settings, self.entity_description.key) if settings is not None else None

    @property
    def extra_state_attributes(self):
        return {"stale": self.coordinator.stale}
