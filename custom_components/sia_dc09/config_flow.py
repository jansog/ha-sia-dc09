"""Config flow and options flow (UI) for the SIA DC-09 transmitter."""
from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.core import callback
from homeassistant.helpers import selector as sel
from homeassistant.helpers.translation import async_get_translations

from .const import (
    CONF_ACCOUNT,
    CONF_ACK_TIMEOUT,
    CONF_BACKUP_HOST,
    CONF_BACKUP_PORT,
    CONF_CID_EVENT,
    CONF_INVERT,
    CONF_KEY,
    CONF_KEY_FORMAT,
    CONF_PANEL,
    CONF_PARTITION,
    CONF_PREFIX,
    CONF_PRIMARY_HOST,
    CONF_PRIMARY_PORT,
    CONF_PROTOCOL,
    CONF_RECEIVER,
    CONF_REPORT_STARTUP,
    CONF_REPORT_UNAVAILABLE,
    CONF_RETRIES,
    CONF_SIA_ALARM,
    CONF_SIA_RESTORE,
    CONF_SUPERVISION,
    CONF_TEST_CONNECTION,
    CONF_TEST_INTERVAL,
    CONF_TRANSPORT,
    CONF_TYPE,
    CONF_USERS,
    CONF_ZONE,
    CONF_ZONES,
    CONNECTION_KEYS,
    DEFAULTS,
    DOMAIN,
    CONF_WALK_CODES,
    WALK_CODES_ALARM,
    WALK_CODES_TEST,
    PROTO_CID,
    PROTO_SIA,
    ZONE_TYPES,
)
from .helpers import (
    format_users,
    merged_conf,
    parse_users,
    test_connection,
    validate_connection,
)

PORT = sel.NumberSelector(sel.NumberSelectorConfig(min=1, max=65535, mode=sel.NumberSelectorMode.BOX))
SECONDS = sel.NumberSelector(
    sel.NumberSelectorConfig(min=0, max=604800, mode=sel.NumberSelectorMode.BOX, unit_of_measurement="s")
)


def _opt(key: str, current: dict[str, Any]) -> vol.Optional:
    """Optional field that shows the current value but may be cleared."""
    return vol.Optional(key, description={"suggested_value": current.get(key)})


def _connection_schema(cur: dict[str, Any]) -> vol.Schema:
    cur = {**DEFAULTS, **cur}
    return vol.Schema(
        {
            vol.Required(CONF_PRIMARY_HOST, default=cur.get(CONF_PRIMARY_HOST, "")): sel.TextSelector(),
            vol.Required(CONF_PRIMARY_PORT, default=cur[CONF_PRIMARY_PORT]): PORT,
            _opt(CONF_BACKUP_HOST, cur): sel.TextSelector(),
            _opt(CONF_BACKUP_PORT, cur): PORT,
            vol.Required(CONF_TRANSPORT, default=cur[CONF_TRANSPORT]): sel.SelectSelector(
                sel.SelectSelectorConfig(options=["tcp", "udp"], translation_key="transport")
            ),
            vol.Required(CONF_PROTOCOL, default=cur[CONF_PROTOCOL]): sel.SelectSelector(
                sel.SelectSelectorConfig(
                    options=[
                        sel.SelectOptionDict(value=PROTO_SIA, label="SIA-DCS"),
                        sel.SelectOptionDict(value=PROTO_CID, label="ADM-CID (Contact ID)"),
                    ]
                )
            ),
            vol.Required(CONF_ACCOUNT, default=cur.get(CONF_ACCOUNT, "")): sel.TextSelector(),
            _opt(CONF_RECEIVER, cur): sel.TextSelector(),
            vol.Required(CONF_PREFIX, default=cur[CONF_PREFIX]): sel.TextSelector(),
            _opt(CONF_KEY, cur): sel.TextSelector(
                sel.TextSelectorConfig(type=sel.TextSelectorType.PASSWORD)
            ),
            vol.Required(CONF_KEY_FORMAT, default=cur[CONF_KEY_FORMAT]): sel.SelectSelector(
                sel.SelectSelectorConfig(options=["ascii", "hex"], translation_key="key_format")
            ),
            vol.Required(CONF_TEST_CONNECTION, default=True): sel.BooleanSelector(),
        }
    )


def _clean_connection(user_input: dict[str, Any]) -> dict[str, Any]:
    data = {k: v for k, v in user_input.items() if k in CONNECTION_KEYS and v not in (None, "")}
    data[CONF_PRIMARY_PORT] = int(data[CONF_PRIMARY_PORT])
    if CONF_BACKUP_PORT in data:
        data[CONF_BACKUP_PORT] = int(data[CONF_BACKUP_PORT])
    data[CONF_ACCOUNT] = data[CONF_ACCOUNT].strip().upper()
    data[CONF_PREFIX] = str(data.get(CONF_PREFIX, "0")).strip().upper()
    if data.get(CONF_RECEIVER):
        data[CONF_RECEIVER] = data[CONF_RECEIVER].strip().upper()
    return data


async def _check_connection(
    user_input: dict[str, Any], base: dict[str, Any]
) -> tuple[dict[str, str], dict[str, str], dict[str, Any] | None]:
    """Validate the connection form. Returns (errors, placeholders, clean data)."""
    errors = validate_connection(user_input)
    placeholders = {"error": ""}
    if errors:
        return errors, placeholders, None
    data = _clean_connection(user_input)
    if user_input.get(CONF_TEST_CONNECTION):
        result = await test_connection(merged_conf({**base, **data}, {}))
        if not result.ok:
            placeholders["error"] = result.error or ""
            return {"base": "cannot_connect"}, placeholders, None
    return errors, placeholders, data


class SiaDc09ConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return SiaDc09OptionsFlow()

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        placeholders = {"error": ""}
        if user_input is not None:
            errors, placeholders, data = await _check_connection(user_input, {})
            if data is not None:
                await self.async_set_unique_id(f"{data[CONF_ACCOUNT]}@{data[CONF_PRIMARY_HOST]}")
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=f"Alarmsentral {data[CONF_ACCOUNT]} ({data[CONF_PRIMARY_HOST]})",
                    data=data,
                    options={
                        CONF_ACK_TIMEOUT: DEFAULTS[CONF_ACK_TIMEOUT],
                        CONF_RETRIES: DEFAULTS[CONF_RETRIES],
                        CONF_SUPERVISION: DEFAULTS[CONF_SUPERVISION],
                        CONF_TEST_INTERVAL: DEFAULTS[CONF_TEST_INTERVAL],
                        CONF_PARTITION: DEFAULTS[CONF_PARTITION],
                        CONF_USERS: {},
                        CONF_ZONES: [],
                        CONF_REPORT_STARTUP: False,
                        CONF_REPORT_UNAVAILABLE: True,
                    },
                )
        schema = _connection_schema(user_input or {})
        return self.async_show_form(
            step_id="user", data_schema=schema, errors=errors, description_placeholders=placeholders
        )

    async def async_step_import(self, import_data: dict[str, Any]) -> ConfigFlowResult:
        """Import legacy YAML configuration once."""
        data = {
            CONF_PRIMARY_HOST: import_data["primary"]["host"],
            CONF_PRIMARY_PORT: import_data["primary"]["port"],
        }
        if import_data.get("backup"):
            data[CONF_BACKUP_HOST] = import_data["backup"]["host"]
            data[CONF_BACKUP_PORT] = import_data["backup"]["port"]
        for key in (CONF_TRANSPORT, CONF_PROTOCOL, CONF_ACCOUNT, CONF_RECEIVER, CONF_PREFIX, CONF_KEY, CONF_KEY_FORMAT):
            if import_data.get(key) not in (None, ""):
                data[key] = import_data[key]
        data[CONF_ACCOUNT] = str(data[CONF_ACCOUNT]).upper()
        options = {
            k: import_data[k]
            for k in (
                CONF_ACK_TIMEOUT, CONF_RETRIES, CONF_SUPERVISION, CONF_TEST_INTERVAL,
                CONF_PARTITION, CONF_PANEL, CONF_USERS, CONF_ZONES,
                CONF_REPORT_STARTUP, CONF_REPORT_UNAVAILABLE,
            )
            if k in import_data
        }
        options[CONF_ZONES] = [dict(z) for z in options.get(CONF_ZONES, [])]
        options[CONF_USERS] = dict(options.get(CONF_USERS, {}))
        await self.async_set_unique_id(f"{data[CONF_ACCOUNT]}@{data[CONF_PRIMARY_HOST]}")
        self._abort_if_unique_id_configured()
        return self.async_create_entry(
            title=f"Alarmsentral {data[CONF_ACCOUNT]} ({data[CONF_PRIMARY_HOST]})",
            data=data,
            options=options,
        )


class SiaDc09OptionsFlow(OptionsFlow):
    """Menu-driven settings: connection, timing, alarm panel/users, zones."""

    def __init__(self) -> None:
        self._data: dict[str, Any] | None = None
        self._options: dict[str, Any] = {}
        self._edit_index: int | None = None

    def _load(self) -> None:
        if self._data is None:
            self._data = dict(self.config_entry.data)
            self._options = dict(self.config_entry.options)
            self._options[CONF_ZONES] = [dict(z) for z in self._options.get(CONF_ZONES, [])]

    @property
    def _cur(self) -> dict[str, Any]:
        return merged_conf(self._data or {}, self._options)

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        self._load()
        menu = ["connection", "timing", "panel", "zone_add"]
        if self._options.get(CONF_ZONES):
            menu.append("zone_select")
        menu.append("save")
        zones = self._cur[CONF_ZONES]
        labels = await self._zone_labels(zones)
        summary = "\n".join(f"- {label}" for label in labels) or "-"
        return self.async_show_menu(
            step_id="init",
            menu_options=menu,
            description_placeholders={
                "account": self._cur[CONF_ACCOUNT],
                "host": f"{self._cur[CONF_PRIMARY_HOST]}:{self._cur[CONF_PRIMARY_PORT]}",
                "zones": summary,
            },
        )

    async def _zone_labels(self, zones: list[dict]) -> list[str]:
        """Readable zone labels: 'Sone 1: Inngangsdør – Innbrudd – inngang/utgang'."""
        try:
            tr = await async_get_translations(
                self.hass, self.hass.config.language, "selector", [DOMAIN]
            )
        except Exception:  # noqa: BLE001 - labels are cosmetic
            tr = {}
        labels = []
        for z in zones:
            ztype = z.get(CONF_TYPE, "burglary")
            type_name = tr.get(
                f"component.{DOMAIN}.selector.zone_type.options.{ztype}", ztype
            )
            state = self.hass.states.get(z["entity_id"])
            name = state.name if state else z["entity_id"]
            labels.append(f"Sone {int(z[CONF_ZONE])}: {name} – {type_name}")
        return labels

    async def async_step_save(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if self._data != dict(self.config_entry.data):
            self.hass.config_entries.async_update_entry(
                self.config_entry,
                data=self._data,
                title=f"Alarmsentral {self._data[CONF_ACCOUNT]} ({self._data[CONF_PRIMARY_HOST]})",
            )
        return self.async_create_entry(data=self._options)

    # -------------------------------------------------------------- connection
    async def async_step_connection(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        self._load()
        errors: dict[str, str] = {}
        placeholders = {"error": ""}
        if user_input is not None:
            errors, placeholders, data = await _check_connection(user_input, self._options)
            if data is not None:
                self._data = data
                return await self.async_step_init()
        return self.async_show_form(
            step_id="connection",
            data_schema=_connection_schema(user_input or self._data or {}),
            errors=errors,
            description_placeholders=placeholders,
        )

    # -------------------------------------------------------------- timing
    async def async_step_timing(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        self._load()
        if user_input is not None:
            self._options.update(
                {
                    CONF_ACK_TIMEOUT: float(user_input[CONF_ACK_TIMEOUT]),
                    CONF_RETRIES: int(user_input[CONF_RETRIES]),
                    CONF_SUPERVISION: int(user_input[CONF_SUPERVISION]),
                    CONF_TEST_INTERVAL: int(user_input[CONF_TEST_INTERVAL]),
                }
            )
            return await self.async_step_init()
        cur = self._cur
        schema = vol.Schema(
            {
                vol.Required(CONF_SUPERVISION, default=cur[CONF_SUPERVISION]): SECONDS,
                vol.Required(CONF_TEST_INTERVAL, default=cur[CONF_TEST_INTERVAL]): SECONDS,
                vol.Required(CONF_ACK_TIMEOUT, default=cur[CONF_ACK_TIMEOUT]): sel.NumberSelector(
                    sel.NumberSelectorConfig(min=1, max=60, step=1, mode=sel.NumberSelectorMode.BOX, unit_of_measurement="s")
                ),
                vol.Required(CONF_RETRIES, default=cur[CONF_RETRIES]): sel.NumberSelector(
                    sel.NumberSelectorConfig(min=1, max=10, mode=sel.NumberSelectorMode.BOX)
                ),
            }
        )
        return self.async_show_form(step_id="timing", data_schema=schema)

    # -------------------------------------------------------------- panel/users
    async def async_step_panel(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        self._load()
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                users = parse_users(user_input.get(CONF_USERS, ""))
            except ValueError:
                errors[CONF_USERS] = "invalid_users"
            else:
                if user_input.get(CONF_PANEL):
                    self._options[CONF_PANEL] = user_input[CONF_PANEL]
                else:
                    self._options.pop(CONF_PANEL, None)
                self._options.update(
                    {
                        CONF_PARTITION: int(user_input[CONF_PARTITION]),
                        CONF_USERS: users,
                        CONF_REPORT_STARTUP: user_input[CONF_REPORT_STARTUP],
                        CONF_REPORT_UNAVAILABLE: user_input[CONF_REPORT_UNAVAILABLE],
                        CONF_WALK_CODES: user_input.get(CONF_WALK_CODES, WALK_CODES_ALARM),
                    }
                )
                return await self.async_step_init()
        cur = self._cur
        schema = vol.Schema(
            {
                _opt(CONF_PANEL, cur): sel.EntitySelector(
                    sel.EntitySelectorConfig(domain="alarm_control_panel")
                ),
                vol.Required(CONF_PARTITION, default=cur[CONF_PARTITION]): sel.NumberSelector(
                    sel.NumberSelectorConfig(min=0, max=99, mode=sel.NumberSelectorMode.BOX)
                ),
                vol.Optional(CONF_USERS, description={"suggested_value": format_users(cur[CONF_USERS])}): sel.TextSelector(
                    sel.TextSelectorConfig(multiline=True)
                ),
                vol.Required(CONF_REPORT_STARTUP, default=cur[CONF_REPORT_STARTUP]): sel.BooleanSelector(),
                vol.Required(CONF_REPORT_UNAVAILABLE, default=cur[CONF_REPORT_UNAVAILABLE]): sel.BooleanSelector(),
                vol.Required(CONF_WALK_CODES, default=cur.get(CONF_WALK_CODES, WALK_CODES_ALARM)): sel.SelectSelector(
                    sel.SelectSelectorConfig(
                        options=[WALK_CODES_ALARM, WALK_CODES_TEST],
                        translation_key="walk_codes",
                        mode=sel.SelectSelectorMode.LIST,
                    )
                ),
            }
        )
        return self.async_show_form(step_id="panel", data_schema=schema, errors=errors)

    # -------------------------------------------------------------- zones
    def _zone_schema(self, cur: dict[str, Any], with_delete: bool) -> vol.Schema:
        fields: dict[Any, Any] = {
            vol.Required("entity_id", default=cur.get("entity_id", vol.UNDEFINED)): sel.EntitySelector(
                sel.EntitySelectorConfig(domain=["binary_sensor", "input_boolean", "switch"])
            ),
            vol.Required(CONF_ZONE, default=cur.get(CONF_ZONE, vol.UNDEFINED)): sel.NumberSelector(
                sel.NumberSelectorConfig(min=0, max=999, mode=sel.NumberSelectorMode.BOX)
            ),
            vol.Required(CONF_TYPE, default=cur.get(CONF_TYPE, "burglary")): sel.SelectSelector(
                sel.SelectSelectorConfig(options=list(ZONE_TYPES), translation_key="zone_type")
            ),
            vol.Required(CONF_INVERT, default=cur.get(CONF_INVERT, False)): sel.BooleanSelector(),
            _opt(CONF_SIA_ALARM, cur): sel.TextSelector(),
            _opt(CONF_SIA_RESTORE, cur): sel.TextSelector(),
            _opt(CONF_CID_EVENT, cur): sel.NumberSelector(
                sel.NumberSelectorConfig(min=0, max=999, mode=sel.NumberSelectorMode.BOX)
            ),
        }
        if with_delete:
            fields[vol.Required("delete", default=False)] = sel.BooleanSelector()
        return vol.Schema(fields)

    def _validate_zone(self, zi: dict[str, Any], skip: int | None) -> tuple[dict[str, str], dict[str, Any]]:
        errors: dict[str, str] = {}
        zone = {
            "entity_id": zi["entity_id"],
            CONF_ZONE: int(zi[CONF_ZONE]),
            CONF_TYPE: zi[CONF_TYPE],
            CONF_INVERT: bool(zi.get(CONF_INVERT)),
        }
        for key in (CONF_SIA_ALARM, CONF_SIA_RESTORE):
            if zi.get(key):
                code = str(zi[key]).strip().upper()
                if len(code) != 2 or not code.isalpha():
                    errors[key] = "invalid_sia_code"
                zone[key] = code
        if zi.get(CONF_CID_EVENT) not in (None, ""):
            zone[CONF_CID_EVENT] = int(zi[CONF_CID_EVENT])
        if zone[CONF_TYPE] == "custom" and not (
            zone.get(CONF_SIA_ALARM) and zone.get(CONF_SIA_RESTORE) and CONF_CID_EVENT in zone
        ):
            errors["base"] = "custom_needs_codes"
        for i, other in enumerate(self._options.get(CONF_ZONES, [])):
            if i == skip:
                continue
            if other["entity_id"] == zone["entity_id"]:
                errors["entity_id"] = "duplicate_entity"
            if int(other[CONF_ZONE]) == zone[CONF_ZONE]:
                errors[CONF_ZONE] = "duplicate_zone"
        return errors, zone

    async def async_step_zone_add(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        self._load()
        errors: dict[str, str] = {}
        if user_input is not None:
            errors, zone = self._validate_zone(user_input, None)
            if not errors:
                self._options.setdefault(CONF_ZONES, []).append(zone)
                return await self.async_step_init()
        return self.async_show_form(
            step_id="zone_add",
            data_schema=self._zone_schema(user_input or {}, with_delete=False),
            errors=errors,
        )

    async def async_step_zone_select(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        self._load()
        zones = self._options.get(CONF_ZONES, [])
        errors: dict[str, str] = {}
        if user_input is not None:
            choice = str(user_input.get("zone_index", ""))
            # Values are "zone_<index>" so no option is ever "0" or empty in the frontend.
            if choice.startswith("zone_") and choice[5:].isdigit() and int(choice[5:]) < len(zones):
                self._edit_index = int(choice[5:])
                return await self.async_step_zone_edit()
            errors["zone_index"] = "select_zone"
        labels = await self._zone_labels(zones)
        options = [
            sel.SelectOptionDict(value=f"zone_{i}", label=label)
            for i, label in enumerate(labels)
        ]
        schema = vol.Schema(
            {
                vol.Required("zone_index"): sel.SelectSelector(
                    sel.SelectSelectorConfig(options=options, mode=sel.SelectSelectorMode.LIST)
                )
            }
        )
        return self.async_show_form(step_id="zone_select", data_schema=schema, errors=errors)

    async def async_step_zone_edit(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        idx = self._edit_index
        zones = self._options.get(CONF_ZONES, [])
        if idx is None or idx >= len(zones):
            return await self.async_step_init()
        errors: dict[str, str] = {}
        if user_input is not None:
            if user_input.get("delete"):
                zones.pop(idx)
                self._edit_index = None
                return await self.async_step_init()
            errors, zone = self._validate_zone(user_input, idx)
            if not errors:
                zones[idx] = zone
                self._edit_index = None
                return await self.async_step_init()
        return self.async_show_form(
            step_id="zone_edit",
            data_schema=self._zone_schema(user_input or zones[idx], with_delete=True),
            errors=errors,
        )
