"""Connectivity sensor for the link to the alarm receiving centre."""
from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .entity import SiaEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    gw = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([SiaConnectionSensor(gw, entry.title), SiaWalkTestSensor(gw, entry.title)])


class SiaConnectionSensor(SiaEntity, BinarySensorEntity):
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY

    def __init__(self, gw, title) -> None:
        super().__init__(gw, title, "connection")

    @property
    def available(self) -> bool:
        return self._gw.connected is not None

    @property
    def is_on(self) -> bool:
        return bool(self._gw.connected)

    @property
    def extra_state_attributes(self) -> dict:
        return {"last_error": self._gw.last_error, "path": self._gw.active_path}


class SiaWalkTestSensor(SiaEntity, BinarySensorEntity):
    """On while a walk test (gangtest) is running."""

    _attr_icon = "mdi:walk"

    def __init__(self, gw, title) -> None:
        super().__init__(gw, title, "walk_test")

    @property
    def is_on(self) -> bool:
        return self._gw.walk_active

    @property
    def extra_state_attributes(self) -> dict:
        gw = self._gw
        zones = sorted(gw.walk_zones)
        return {
            "ends_at": gw.walk_until.isoformat() if gw.walk_until else None,
            "codes": gw.walk_mode if gw.walk_active else gw.walk_codes,
            "zones": zones,
            "tested": {z: gw.walk_results[z] for z in sorted(gw.walk_results)},
            "not_tested": [z for z in zones if z not in gw.walk_results],
        }
