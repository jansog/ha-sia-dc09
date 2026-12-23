"""SIA DC-09 transmitter for Home Assistant (set up from the UI; YAML is imported).

Forwards alarm events (e.g. Alarmo + Konnected Alarm Panel Pro zones) to an
external alarm receiving centre (ARC) over IP using ANSI/SIA DC-09,
with SIA-DCS or ADM-CID (Contact ID) payloads and optional AES encryption.
"""
from __future__ import annotations

import logging

import voluptuous as vol

from homeassistant.config_entries import SOURCE_IMPORT, ConfigEntry
from homeassistant.const import EVENT_HOMEASSISTANT_STOP, Platform
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType

from .const import (
    CONF_ACCOUNT,
    CONF_ACK_TIMEOUT,
    CONF_BACKUP,
    CONF_CID_EVENT,
    CONF_ENTRY_ID,
    CONF_INVERT,
    CONF_KEY,
    CONF_KEY_FORMAT,
    CONF_PANEL,
    CONF_PARTITION,
    CONF_PREFIX,
    CONF_PRIMARY,
    CONF_PROTOCOL,
    CONF_RECEIVER,
    CONF_REPORT_STARTUP,
    CONF_REPORT_UNAVAILABLE,
    CONF_RETRIES,
    CONF_SIA_ALARM,
    CONF_SIA_RESTORE,
    CONF_SUPERVISION,
    CONF_TEST_INTERVAL,
    CONF_TRANSPORT,
    CONF_TYPE,
    CONF_USERS,
    CONF_ZONE,
    CONF_ZONES,
    DOMAIN,
    EV_TEST,
    WALK_DEFAULT_MINUTES,
    WALK_MAX_MINUTES,
    PROTO_CID,
    PROTO_SIA,
    ZONE_TYPES,
)
from .gateway import SiaGateway
from .helpers import build_transmitter, merged_conf

_LOGGER = logging.getLogger(__name__)

HEX = r"^[0-9A-Fa-f]+$"
SIA_CODE = vol.All(cv.string, vol.Upper, vol.Match(r"^[A-Z]{2}$"))
ZONE_NUM = vol.All(vol.Coerce(int), vol.Range(min=0, max=999))

ENDPOINT_SCHEMA = vol.Schema(
    {vol.Required("host"): cv.string, vol.Required("port"): cv.port}
)


def _check_custom(zone: dict) -> dict:
    if zone[CONF_TYPE] == "custom" and not (
        zone.get(CONF_SIA_ALARM) and zone.get(CONF_SIA_RESTORE) and CONF_CID_EVENT in zone
    ):
        raise vol.Invalid("type 'custom' needs sia_alarm, sia_restore and cid_event")
    return zone


ZONE_SCHEMA = vol.All(
    vol.Schema(
        {
            vol.Required("entity_id"): cv.entity_id,
            vol.Required(CONF_ZONE): ZONE_NUM,
            vol.Optional(CONF_TYPE, default="burglary"): vol.In(list(ZONE_TYPES)),
            vol.Optional(CONF_INVERT, default=False): cv.boolean,
            vol.Optional(CONF_SIA_ALARM): SIA_CODE,
            vol.Optional(CONF_SIA_RESTORE): SIA_CODE,
            vol.Optional(CONF_CID_EVENT): vol.All(vol.Coerce(int), vol.Range(min=0, max=999)),
        }
    ),
    _check_custom,
)

CONFIG_SCHEMA = vol.Schema(
    {
        DOMAIN: vol.Schema(
            {
                vol.Required(CONF_ACCOUNT): vol.All(
                    cv.string, vol.Match(r"^[0-9A-Fa-f]{3,16}$")
                ),
                vol.Optional(CONF_RECEIVER): vol.All(
                    cv.string, vol.Match(r"^[0-9A-Fa-f]{1,6}$")
                ),
                vol.Optional(CONF_PREFIX, default="0"): vol.All(
                    cv.string, vol.Match(r"^[0-9A-Fa-f]{1,6}$")
                ),
                vol.Optional(CONF_PROTOCOL, default=PROTO_SIA): vol.In([PROTO_SIA, PROTO_CID]),
                vol.Optional(CONF_KEY): cv.string,
                vol.Optional(CONF_KEY_FORMAT, default="ascii"): vol.In(["ascii", "hex"]),
                vol.Optional(CONF_TRANSPORT, default="tcp"): vol.In(["tcp", "udp"]),
                vol.Required(CONF_PRIMARY): ENDPOINT_SCHEMA,
                vol.Optional(CONF_BACKUP): ENDPOINT_SCHEMA,
                vol.Optional(CONF_ACK_TIMEOUT, default=10): vol.All(
                    vol.Coerce(float), vol.Range(min=1, max=60)
                ),
                vol.Optional(CONF_RETRIES, default=3): vol.All(
                    vol.Coerce(int), vol.Range(min=1, max=10)
                ),
                vol.Optional(CONF_SUPERVISION, default=0): vol.All(
                    vol.Coerce(int), vol.Range(min=0, max=86400)
                ),
                vol.Optional(CONF_TEST_INTERVAL, default=0): vol.All(
                    vol.Coerce(int), vol.Range(min=0, max=604800)
                ),
                vol.Optional(CONF_PARTITION, default=1): vol.All(
                    vol.Coerce(int), vol.Range(min=0, max=99)
                ),
                vol.Optional(CONF_PANEL): cv.entity_id,
                vol.Optional(CONF_USERS, default={}): {cv.string: ZONE_NUM},
                vol.Optional(CONF_ZONES, default=[]): vol.All(cv.ensure_list, [ZONE_SCHEMA]),
                vol.Optional(CONF_REPORT_STARTUP, default=False): cv.boolean,
                vol.Optional(CONF_REPORT_UNAVAILABLE, default=True): cv.boolean,
            }
        )
    },
    extra=vol.ALLOW_EXTRA,
)

SEND_EVENT_SCHEMA = vol.Schema(
    {
        vol.Optional("sia_code"): SIA_CODE,
        vol.Optional("cid_event"): vol.All(vol.Coerce(int), vol.Range(min=0, max=999)),
        vol.Optional("cid_qualifier", default=1): vol.All(vol.Coerce(int), vol.In([1, 3, 6])),
        vol.Optional("zone", default=0): ZONE_NUM,
        vol.Optional("partition"): vol.All(vol.Coerce(int), vol.Range(min=0, max=99)),
        vol.Optional("description", default=""): cv.string,
        vol.Optional(CONF_ENTRY_ID): cv.string,
    }
)


PLATFORMS = [Platform.BINARY_SENSOR, Platform.SENSOR, Platform.BUTTON]


def _gateways(hass: HomeAssistant) -> dict[str, SiaGateway]:
    return hass.data.setdefault(DOMAIN, {})


def _target(hass: HomeAssistant, call: ServiceCall) -> SiaGateway:
    gateways = _gateways(hass)
    entry_id = call.data.get(CONF_ENTRY_ID)
    if entry_id:
        if entry_id not in gateways:
            raise HomeAssistantError(f"Ukjent eller ikke lastet oppføring: {entry_id}")
        return gateways[entry_id]
    if len(gateways) == 1:
        return next(iter(gateways.values()))
    if not gateways:
        raise HomeAssistantError("SIA DC-09 er ikke satt opp")
    raise HomeAssistantError("Flere alarmsentraler er satt opp: oppgi config_entry_id")


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Register services and import legacy YAML configuration."""

    async def handle_send_event(call: ServiceCall) -> None:
        gateway = _target(hass, call)
        d = call.data
        try:
            gateway.queue_event(
                d.get("sia_code"),
                d.get("cid_event"),
                d["cid_qualifier"],
                zone=d["zone"],
                partition=d.get("partition"),
                description=d["description"],
            )
        except ValueError as err:
            raise HomeAssistantError(str(err)) from err

    async def handle_send_test(call: ServiceCall) -> None:
        _target(hass, call).queue_event(*EV_TEST, zone=0, description="Manuell testrapport")

    async def handle_walk_start(call: ServiceCall) -> None:
        try:
            _target(hass, call).async_walk_start(
                call.data["duration"], call.data.get("zones"), call.data.get("codes")
            )
        except ValueError as err:
            raise HomeAssistantError(str(err)) from err

    async def handle_walk_stop(call: ServiceCall) -> None:
        _target(hass, call).async_walk_stop("stoppet av bruker")

    hass.services.async_register(
        DOMAIN, "walk_test_start", handle_walk_start,
        vol.Schema({
            vol.Optional("duration", default=WALK_DEFAULT_MINUTES): vol.All(
                vol.Coerce(int), vol.Range(min=1, max=WALK_MAX_MINUTES)
            ),
            vol.Optional("zones"): vol.All(cv.ensure_list, [ZONE_NUM]),
            vol.Optional("codes"): vol.In(["alarm", "test"]),
            vol.Optional(CONF_ENTRY_ID): cv.string,
        }),
    )
    hass.services.async_register(
        DOMAIN, "walk_test_stop", handle_walk_stop,
        vol.Schema({vol.Optional(CONF_ENTRY_ID): cv.string}),
    )
    hass.services.async_register(DOMAIN, "send_event", handle_send_event, SEND_EVENT_SCHEMA)
    hass.services.async_register(
        DOMAIN, "send_test", handle_send_test,
        vol.Schema({vol.Optional(CONF_ENTRY_ID): cv.string}),
    )

    if DOMAIN in config:
        hass.async_create_task(
            hass.config_entries.flow.async_init(
                DOMAIN, context={"source": SOURCE_IMPORT}, data=dict(config[DOMAIN])
            )
        )
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    conf = merged_conf(dict(entry.data), dict(entry.options))
    try:
        tx = build_transmitter(conf)
    except ValueError as err:
        _LOGGER.error("Ugyldig konfigurasjon for %s: %s", entry.title, err)
        return False
    gateway = SiaGateway(hass, entry.entry_id, conf, tx)
    _gateways(hass)[entry.entry_id] = gateway
    await gateway.async_start()
    entry.async_on_unload(
        hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STOP, gateway.async_stop)
    )
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def _async_update_listener(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    gateway = _gateways(hass).pop(entry.entry_id, None)
    if gateway:
        await gateway.async_stop()
    return ok
