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
    async_add_entities([SiaConnectionSensor(hass.data[DOMAIN][entry.entry_id], entry.title)])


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
