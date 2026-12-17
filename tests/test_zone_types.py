"""Sonetyper med Contact ID-koder som SATEL INTEGRA bruker."""
import pytest
from homeassistant.data_entry_flow import FlowResultType

from tests.test_integration import KEY, _create_via_ui, _options, _receiver, _settle
from sia_dc09.protocol import parse_key


@pytest.fixture(autouse=True)
def auto_enable(enable_custom_integrations):
    yield


async def test_integra_codes(hass):
    frames = []
    srv, port = await _receiver(frames, parse_key(KEY))
    hass.states.async_set("alarm_control_panel.alarmo", "disarmed")
    for e in ("door", "pir", "safe", "smoke", "panic"):
        hass.states.async_set(f"binary_sensor.{e}", "off")
    result = await _create_via_ui(hass, port, "ADM-CID")
    entry = result["result"]
    await _settle(hass)
    result = await _options(hass, entry, [
        ("panel", {"alarm_panel": "alarm_control_panel.alarmo", "partition": 1,
                   "users": "Ola=2", "report_startup": False, "report_unavailable": False}),
        ("zone_add", {"entity_id": "binary_sensor.door", "zone": 1, "type": "entry_exit", "invert": False}),
        ("zone_add", {"entity_id": "binary_sensor.pir", "zone": 2, "type": "interior", "invert": False}),
        ("zone_add", {"entity_id": "binary_sensor.safe", "zone": 3, "type": "burglary_24h", "invert": False}),
        ("zone_add", {"entity_id": "binary_sensor.smoke", "zone": 4, "type": "fire_smoke", "invert": False}),
        ("zone_add", {"entity_id": "binary_sensor.panic", "zone": 5, "type": "panic_silent", "invert": False}),
        ("save", None),
    ])
    assert result["type"] is FlowResultType.CREATE_ENTRY, result
    await _settle(hass)
    frames.clear()

    # 24 t, røyk og stille overfall meldes selv om anlegget er frakoblet.
    for e in ("safe", "smoke", "panic"):
        hass.states.async_set(f"binary_sensor.{e}", "on")
        hass.states.async_set(f"binary_sensor.{e}", "off")
    # Innbrudd via panelet: inngang/utgang og innvendig.
    hass.states.async_set("alarm_control_panel.alarmo", "armed_away", {"changed_by": "Ola"})
    hass.states.async_set("binary_sensor.door", "on")
    hass.states.async_set("binary_sensor.pir", "on")
    hass.states.async_set("alarm_control_panel.alarmo", "triggered", {
        "changed_by": "Ola", "open_sensors": {"binary_sensor.door": "on", "binary_sensor.pir": "on"}})
    hass.states.async_set("alarm_control_panel.alarmo", "disarmed", {"changed_by": "Ola"})
    await hass.async_block_till_done()
    await _settle(hass, frames, 13)

    events = [f.data for f in frames if f.msg_id != "NULL"]
    assert events == [
        "#1234|1133 01 003", "#1234|3133 01 003",
        "#1234|1111 01 004", "#1234|3111 01 004",
        "#1234|1122 01 005", "#1234|3122 01 005",
        "#1234|3401 01 002",
        "#1234|1134 01 001", "#1234|1132 01 002",
        "#1234|3134 01 001", "#1234|3132 01 002",
        "#1234|1406 01 002", "#1234|1401 01 002",
    ], events
    await hass.config_entries.async_unload(entry.entry_id)
    srv.close()
