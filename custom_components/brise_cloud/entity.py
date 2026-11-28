"""Device registry information shared by the C200 entities."""
from homeassistant.helpers.entity import DeviceInfo

from .const import DOMAIN


def device_info(coordinator) -> DeviceInfo:
    return DeviceInfo(
        identifiers={(DOMAIN, coordinator.device_id)},
        name=coordinator.device_name,
        manufacturer="BRISE / Aether Services",
        model="C200",
    )
