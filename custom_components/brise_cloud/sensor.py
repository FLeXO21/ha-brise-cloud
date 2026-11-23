"""BRISE Cloud sensors, including APK-verified C200 air-quality readings."""
from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.helpers.entity import DeviceInfo, EntityCategory
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .air_quality import parse_c200_air_quality
from .const import CONF_DEVICE_ID, DOMAIN


@dataclass(frozen=True, kw_only=True)
class BriseSensorDescription(SensorEntityDescription):
    value_key: str


AIR_QUALITY_SENSORS: tuple[BriseSensorDescription, ...] = (
    BriseSensorDescription(
        key="pm25", value_key="pm25", name="PM2.5",
        native_unit_of_measurement="µg/m³",
        device_class=SensorDeviceClass.PM25,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:molecule",
    ),
    BriseSensorDescription(
        key="temperature", value_key="temperature", name="Temperatuur",
        native_unit_of_measurement="°C",
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    BriseSensorDescription(
        key="humidity", value_key="humidity", name="Luchtvochtigheid",
        native_unit_of_measurement="%",
        device_class=SensorDeviceClass.HUMIDITY,
        state_class=SensorStateClass.MEASUREMENT,
    ),
    BriseSensorDescription(
        key="voc_level", value_key="voc_level", name="VOC-niveau (BRISE)",
        icon="mdi:chemical-weapon",
    ),
    BriseSensorDescription(
        key="air_quality_level", value_key="air_quality_level",
        name="Luchtkwaliteitsniveau (BRISE)", icon="mdi:air-filter",
    ),
    BriseSensorDescription(
        key="voc_raw", value_key="voc_raw", name="VOC ruwe sensorwaarde",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        icon="mdi:chart-line",
    ),
)


def _device_info(coordinator) -> DeviceInfo:
    return DeviceInfo(
        identifiers={(DOMAIN, coordinator.device_id)},
        name=coordinator.device_name,
        manufacturer="BRISE / Aether Services",
        model="C200",
    )


async def async_setup_entry(hass, entry, async_add_entities):
    async_add_entities([
        entity
        for coordinator in entry.runtime_data.coordinators
        for entity in (
            BriseCloudStatus(coordinator),
            *(BriseAirQualitySensor(coordinator, desc) for desc in AIR_QUALITY_SENSORS),
        )
    ])


class BriseCloudStatus(CoordinatorEntity, SensorEntity):
    _attr_name = "BRISE cloud-API"
    _attr_icon = "mdi:cloud-check"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator):
        super().__init__(coordinator)
        # Preserve the original entity's unique ID when upgrading.
        self._attr_unique_id = f"brise_{coordinator.identity_prefix}_api"
        self._attr_device_info = _device_info(coordinator)

    @property
    def native_value(self):
        data = self.coordinator.data
        if self.coordinator.stale:
            return "stale"
        if not isinstance(data, dict):
            return "unknown"
        return str(data.get("status", "response_received"))

    @property
    def extra_state_attributes(self):
        # Never expose credentials, IDs, device metadata or raw server replies.
        data = self.coordinator.data
        return {"stale": self.coordinator.stale, "response_fields": ", ".join(sorted(data.keys())[:32])} if isinstance(data, dict) else {"stale": self.coordinator.stale}


class BriseAirQualitySensor(CoordinatorEntity, SensorEntity):
    """One numeric reading decoded from the already-polled C200 cmdRep.CW."""
    entity_description: BriseSensorDescription

    def __init__(self, coordinator, description: BriseSensorDescription):
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"brise_{coordinator.identity_prefix}_{description.key}"
        self._attr_device_info = _device_info(coordinator)

    @property
    def available(self) -> bool:
        return super().available and parse_c200_air_quality(self.coordinator.data) is not None

    @property
    def extra_state_attributes(self):
        return {"stale": self.coordinator.stale}

    @property
    def native_value(self):
        measurements = parse_c200_air_quality(self.coordinator.data)
        return getattr(measurements, self.entity_description.value_key) if measurements is not None else None
