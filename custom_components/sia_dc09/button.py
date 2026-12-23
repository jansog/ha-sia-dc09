"""Buttons: send a test report or a heartbeat now."""
from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from homeassistant.exceptions import HomeAssistantError

from .const import DOMAIN, EV_TEST, WALK_DEFAULT_MINUTES
from .entity import SiaEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    gw = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([
        SiaTestButton(gw, entry.title),
        SiaHeartbeatButton(gw, entry.title),
        SiaWalkStartButton(gw, entry.title),
        SiaWalkStopButton(gw, entry.title),
    ])


class SiaTestButton(SiaEntity, ButtonEntity):
    _attr_icon = "mdi:send-check"

    def __init__(self, gw, title) -> None:
        super().__init__(gw, title, "send_test")

    async def async_press(self) -> None:
        self._gw.queue_event(*EV_TEST, zone=0, description="Manuell testrapport")


class SiaHeartbeatButton(SiaEntity, ButtonEntity):
    _attr_icon = "mdi:heart-pulse"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, gw, title) -> None:
        super().__init__(gw, title, "heartbeat")

    async def async_press(self) -> None:
        self._gw.request_heartbeat()


class SiaWalkStartButton(SiaEntity, ButtonEntity):
    _attr_icon = "mdi:walk"

    def __init__(self, gw, title) -> None:
        super().__init__(gw, title, "walk_test_start")

    async def async_press(self) -> None:
        try:
            self._gw.async_walk_start(WALK_DEFAULT_MINUTES)
        except ValueError as err:
            raise HomeAssistantError(str(err)) from err


class SiaWalkStopButton(SiaEntity, ButtonEntity):
    _attr_icon = "mdi:stop-circle-outline"

    def __init__(self, gw, title) -> None:
        super().__init__(gw, title, "walk_test_stop")

    async def async_press(self) -> None:
        self._gw.async_walk_stop("stoppet av bruker")
