"""Status sensors: queue, last event, last ACK, active receiver, last error."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .entity import SiaEntity
from .gateway import SiaGateway


@dataclass(frozen=True, kw_only=True)
class SiaSensorDescription(SensorEntityDescription):
    value: Callable[[SiaGateway], Any]
    attrs: Callable[[SiaGateway], dict] | None = None


SENSORS = (
    SiaSensorDescription(
        key="queue",
        icon="mdi:tray-full",
        state_class=SensorStateClass.MEASUREMENT,
        value=lambda gw: gw.queue_length,
    ),
    SiaSensorDescription(
        key="last_event",
        icon="mdi:alarm-light-outline",
        value=lambda gw: gw.last_event,
        attrs=lambda gw: {
            "time": gw.last_event_time.isoformat() if gw.last_event_time else None,
            "changed_by": gw.last_changed_by,
            "user_number": gw.last_user,
        },
    ),
    SiaSensorDescription(
        key="last_ack",
        device_class=SensorDeviceClass.TIMESTAMP,
        value=lambda gw: gw.last_ack,
        attrs=lambda gw: {"address": gw.active_address},
    ),
    SiaSensorDescription(
        key="active_path",
        icon="mdi:server-network",
        device_class=SensorDeviceClass.ENUM,
        options=["primary", "backup"],
        entity_category=EntityCategory.DIAGNOSTIC,
        value=lambda gw: gw.active_path,
        attrs=lambda gw: {
            "address": gw.active_address,
            "primary": next((f"{e.host}:{e.port}" for e in gw.tx.endpoints if e.name == "primary"), None),
            "backup": next((f"{e.host}:{e.port}" for e in gw.tx.endpoints if e.name == "backup"), None),
            "transport": gw.transport.upper(),
        },
    ),
    SiaSensorDescription(
        key="last_error",
        icon="mdi:alert-circle-outline",
        entity_category=EntityCategory.DIAGNOSTIC,
        value=lambda gw: (gw.last_error or "")[:255] or None,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    gw = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(SiaSensor(gw, entry.title, d) for d in SENSORS)


class SiaSensor(SiaEntity, SensorEntity):
    entity_description: SiaSensorDescription

    def __init__(self, gw: SiaGateway, title: str, desc: SiaSensorDescription) -> None:
        super().__init__(gw, title, desc.key)
        self.entity_description = desc

    @property
    def native_value(self):
        return self.entity_description.value(self._gw)

    @property
    def extra_state_attributes(self) -> dict | None:
        if self.entity_description.attrs:
            return self.entity_description.attrs(self._gw)
        return None
