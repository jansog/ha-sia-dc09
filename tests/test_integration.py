"""End-to-end tests in Home Assistant: UI config flow, options menu, events."""
import asyncio
import sys
from pathlib import Path

import pytest
from homeassistant import config_entries
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.setup import async_setup_component

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "custom_components"))
from sia_dc09.protocol import build_frame, parse_frame, parse_key  # noqa: E402

KEY = "0123456789ABCDEF"


@pytest.fixture(autouse=True)
def auto_enable(enable_custom_integrations):
    yield


async def _receiver(frames, key):
    async def handle(reader, writer):
        raw = await reader.readuntil(b"\r")
        f = parse_frame(raw, key)
        frames.append(f)
        writer.write(build_frame("ACK", f.seq, f.account, prefix=f.prefix, key=key))
        await writer.drain()
        writer.close()

    srv = await asyncio.start_server(handle, "127.0.0.1", 0)
    return srv, srv.sockets[0].getsockname()[1]


async def _settle(hass, frames=None, n=0):
    for _ in range(100):
        await hass.async_block_till_done()
        if frames is None or len([f for f in frames if f.msg_id != "NULL"]) >= n:
            if frames is None:
                return
            break
        await asyncio.sleep(0.05)
    await hass.async_block_till_done()


async def _create_via_ui(hass, port, protocol, test=True):
    result = await hass.config_entries.flow.async_init(
        "sia_dc09", context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM and result["step_id"] == "user"
    return await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            "host": "127.0.0.1",
            "port": port,
            "transport": "tcp",
            "protocol": protocol,
            "account": "1234",
            "line_prefix": "0",
            "encryption_key": KEY,
            "key_format": "ascii",
            "test_connection": test,
        },
    )


async def _options(hass, entry, steps):
    """Drive the options menu: steps = [(menu_choice, form_input_or_None), ...]."""
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.MENU
    for choice, form in steps:
        result = await hass.config_entries.options.async_configure(
            result["flow_id"], {"next_step_id": choice}
        )
        if form is not None:
            assert result["type"] is FlowResultType.FORM, result
            result = await hass.config_entries.options.async_configure(result["flow_id"], form)
        if choice == "zone_select":
            continue
        if result["type"] is FlowResultType.FORM:
            return result
    return result


async def test_validation_errors(hass):
    result = await hass.config_entries.flow.async_init(
        "sia_dc09", context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {"host": "127.0.0.1", "port": 1, "transport": "tcp", "protocol": "SIA-DCS",
         "account": "XYZ", "line_prefix": "0", "encryption_key": "short",
         "key_format": "ascii", "test_connection": False},
    )
    assert result["errors"] == {"account": "invalid_account", "encryption_key": "invalid_key"}


async def test_connection_test_fails(hass):
    srv, port = await _receiver([], None)
    srv.close()
    await srv.wait_closed()
    result = await _create_via_ui(hass, port, "SIA-DCS", test=True)
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "cannot_connect"}
    assert result["description_placeholders"]["error"]


@pytest.mark.parametrize("protocol", ["SIA-DCS", "ADM-CID"])
async def test_ui_setup_and_events(hass, protocol):
    key = parse_key(KEY)
    frames = []
    srv, port = await _receiver(frames, key)

    hass.states.async_set("alarm_control_panel.alarmo", "disarmed")
    hass.states.async_set("binary_sensor.door", "off")
    hass.states.async_set("binary_sensor.smoke", "off")

    result = await _create_via_ui(hass, port, protocol)
    assert result["type"] is FlowResultType.CREATE_ENTRY, result
    entry = result["result"]
    await _settle(hass)

    # Options: panel + users, timing, two zones; then an invalid duplicate zone.
    result = await _options(hass, entry, [
        ("panel", {"alarm_panel": "alarm_control_panel.alarmo", "partition": 1,
                   "users": "Ola=2\nKari=3", "report_startup": False, "report_unavailable": True}),
        ("timing", {"supervision_interval": 3600, "test_report_interval": 0,
                    "ack_timeout": 5, "retries": 2}),
        ("zone_add", {"entity_id": "binary_sensor.door", "zone": 1, "type": "burglary", "invert": False}),
        ("zone_add", {"entity_id": "binary_sensor.smoke", "zone": 10, "type": "fire", "invert": False}),
        ("zone_add", {"entity_id": "binary_sensor.smoke", "zone": 1, "type": "fire", "invert": False}),
    ])
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"entity_id": "duplicate_entity", "zone": "duplicate_zone"}

    result = await _options(hass, entry, [
        ("panel", {"alarm_panel": "alarm_control_panel.alarmo", "partition": 1,
                   "users": "Ola=2", "report_startup": False, "report_unavailable": True}),
        ("timing", {"supervision_interval": 3600, "test_report_interval": 0,
                    "ack_timeout": 5, "retries": 2}),
        ("zone_add", {"entity_id": "binary_sensor.door", "zone": 1, "type": "burglary", "invert": False}),
        ("zone_add", {"entity_id": "binary_sensor.smoke", "zone": 10, "type": "fire", "invert": False}),
        ("save", None),
    ])
    assert result["type"] is FlowResultType.CREATE_ENTRY, result
    await _settle(hass)
    assert len(entry.options["zones"]) == 2
    assert entry.options["users"] == {"Ola": 2}

    frames.clear()
    hass.states.async_set("alarm_control_panel.alarmo", "arming", {"changed_by": "Ola"})
    hass.states.async_set("alarm_control_panel.alarmo", "armed_away", {"changed_by": "Ola"})
    hass.states.async_set("binary_sensor.door", "on")
    hass.states.async_set("alarm_control_panel.alarmo", "pending", {"changed_by": "Ola"})
    hass.states.async_set(
        "alarm_control_panel.alarmo", "triggered",
        {"changed_by": "Ola", "open_sensors": {"binary_sensor.door": "on"}},
    )
    hass.states.async_set("alarm_control_panel.alarmo", "disarmed", {"changed_by": "Ola"})
    hass.states.async_set("binary_sensor.smoke", "on")
    hass.states.async_set("binary_sensor.smoke", "off")
    hass.states.async_set("binary_sensor.door", "unavailable")
    await hass.async_block_till_done()
    await _settle(hass, frames, 8)

    events = [f.data for f in frames if f.msg_id != "NULL"]
    assert all(f.encrypted for f in frames)
    if protocol == "SIA-DCS":
        assert events == [
            "#1234|Nri1/CL002", "#1234|Nri1/BA001", "#1234|Nri1/BH001", "#1234|Nri1/BC002",
            "#1234|Nri1/OP002", "#1234|Nri1/FA010", "#1234|Nri1/FH010", "#1234|Nri1/BT001",
        ]
    else:
        assert events == [
            "#1234|3401 01 002", "#1234|1130 01 001", "#1234|3130 01 001", "#1234|1406 01 002",
            "#1234|1401 01 002", "#1234|1110 01 010", "#1234|3110 01 010", "#1234|1380 01 001",
        ]

    # Status entities on the device, and buttons
    from homeassistant.helpers import entity_registry as er
    reg = er.async_get(hass)
    ents = {e.translation_key: e.entity_id for e in er.async_entries_for_config_entry(reg, entry.entry_id)}
    assert set(ents) == {"connection", "queue", "last_event", "last_ack", "active_path",
                         "last_error", "send_test", "heartbeat",
                         "walk_test", "walk_test_start", "walk_test_stop"}
    assert hass.states.get(ents["connection"]).state == "on"
    assert hass.states.get(ents["queue"]).state == "0"
    assert hass.states.get(ents["active_path"]).state == "primary"
    assert hass.states.get(ents["last_ack"]).state not in ("unknown", "unavailable")

    frames.clear()
    await hass.services.async_call("button", "press", {"entity_id": ents["send_test"]}, blocking=True)
    await hass.services.async_call("button", "press", {"entity_id": ents["heartbeat"]}, blocking=True)
    await _settle(hass, frames, 1)
    await asyncio.sleep(0.2)
    await hass.async_block_till_done()
    ids = [(f.msg_id, f.data) for f in frames]
    assert (protocol, "#1234|Nri1/RP000" if protocol == "SIA-DCS" else "#1234|1602 01 000") in ids
    assert any(m == "NULL" for m, _ in ids)

    # Edit then delete a zone through the menu
    result = await _options(hass, entry, [
        ("zone_select", {"zone_index": "zone_1"}),
    ])
    assert result["step_id"] == "zone_edit"
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"entity_id": "binary_sensor.smoke", "zone": 10, "type": "fire",
                            "invert": False, "delete": True})
    assert result["type"] is FlowResultType.MENU
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": "save"})
    await _settle(hass)
    assert [z["entity_id"] for z in entry.options["zones"]] == ["binary_sensor.door"]

    assert await hass.config_entries.async_unload(entry.entry_id)
    srv.close()


async def test_yaml_import(hass):
    frames = []
    srv, port = await _receiver(frames, None)
    assert await async_setup_component(hass, "sia_dc09", {"sia_dc09": {
        "account": "abcd", "primary": {"host": "127.0.0.1", "port": port},
        "supervision_interval": 60,
        "zones": [{"entity_id": "binary_sensor.x", "zone": 3, "type": "water"}]}})
    await _settle(hass)
    entries = hass.config_entries.async_entries("sia_dc09")
    assert len(entries) == 1
    e = entries[0]
    assert e.data["account"] == "ABCD" and e.data["port"] == port
    assert e.options["zones"][0]["zone"] == 3
    srv.close()


async def test_diagnostics_redacts_key(hass):
    frames = []
    srv, port = await _receiver(frames, parse_key(KEY))
    result = await _create_via_ui(hass, port, "SIA-DCS", test=False)
    entry = result["result"]
    await _settle(hass)
    from sia_dc09.diagnostics import async_get_config_entry_diagnostics
    diag = await async_get_config_entry_diagnostics(hass, entry)
    assert diag["data"]["encryption_key"] == "**REDACTED**"
    srv.close()
