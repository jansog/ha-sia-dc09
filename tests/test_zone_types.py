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


async def test_user_number_and_warning(hass, caplog):
    frames = []
    srv, port = await _receiver(frames, parse_key(KEY))
    hass.states.async_set("alarm_control_panel.alarmo", "disarmed")
    result = await _create_via_ui(hass, port, "SIA-DCS")
    entry = result["result"]
    await _settle(hass)
    await _options(hass, entry, [
        ("panel", {"alarm_panel": "alarm_control_panel.alarmo", "partition": 1,
                   "users": "Jan=1", "report_startup": False, "report_unavailable": False}),
        ("save", None),
    ])
    await _settle(hass)
    frames.clear()
    hass.states.async_set("alarm_control_panel.alarmo", "armed_away", {"changed_by": "jan"})
    hass.states.async_set("alarm_control_panel.alarmo", "disarmed", {"changed_by": "Kari"})
    hass.states.async_set("alarm_control_panel.alarmo", "armed_home", {})
    await hass.async_block_till_done()
    await _settle(hass, frames, 3)
    assert [f.data for f in frames if f.msg_id != "NULL"] == [
        "#1234|Nri1/CL001", "#1234|Nri1/OP000", "#1234|Nri1/NL000"]
    assert "Ukjent bruker 'Kari'" in caplog.text
    assert "oppga ingen bruker" in caplog.text
    st = [s for s in hass.states.async_all("sensor") if "changed_by" in s.attributes][0]
    assert st.attributes["changed_by"] is None and st.attributes["user_number"] == 0
    await hass.config_entries.async_unload(entry.entry_id)
    srv.close()


async def test_no_restore_after_restart(hass):
    """Ved oppstart går sensorer fra unavailable til vanlig tilstand: ingen BJ/FJ uten at BT/FT er sendt."""
    frames = []
    srv, port = await _receiver(frames, parse_key(KEY))
    hass.states.async_set("binary_sensor.door", "unavailable")
    hass.states.async_set("binary_sensor.smoke", "unavailable")
    result = await _create_via_ui(hass, port, "SIA-DCS")
    entry = result["result"]
    await _settle(hass)
    await _options(hass, entry, [
        ("panel", {"partition": 1, "users": "", "report_startup": False, "report_unavailable": True}),
        ("zone_add", {"entity_id": "binary_sensor.door", "zone": 1, "type": "entry_exit", "invert": False}),
        ("zone_add", {"entity_id": "binary_sensor.smoke", "zone": 6, "type": "fire", "invert": False}),
        ("save", None),
    ])
    await _settle(hass)
    frames.clear()
    # Oppstart: sensorene får sin vanlige tilstand. Ingenting skal sendes.
    hass.states.async_set("binary_sensor.door", "off")
    hass.states.async_set("binary_sensor.smoke", "off")
    # Ekte feil og gjenoppretting sendes fortsatt, og bare én gang.
    hass.states.async_set("binary_sensor.door", "unavailable")
    hass.states.async_set("binary_sensor.door", "off")
    hass.states.async_set("binary_sensor.door", "off", {"x": 1})
    await hass.async_block_till_done()
    await _settle(hass, frames, 2)
    assert [f.data for f in frames if f.msg_id != "NULL"] == ["#1234|Nri1/BT001", "#1234|Nri1/BJ001"]
    await hass.config_entries.async_unload(entry.entry_id)
    srv.close()


async def test_active_address_shown(hass):
    frames = []
    srv, port = await _receiver(frames, parse_key(KEY))
    result = await _create_via_ui(hass, port, "SIA-DCS")
    entry = result["result"]
    await _settle(hass)
    import asyncio
    for _ in range(50):
        st = [s for s in hass.states.async_all("sensor") if "primary" in s.attributes][0]
        if st.state == "primary":
            break
        await hass.services.async_call("button", "press", {"entity_id": [
            e.entity_id for e in hass.states.async_all("button") if "heartbeat" in e.entity_id]}, blocking=True)
        await asyncio.sleep(0.05)
        await hass.async_block_till_done()
    assert st.state == "primary"
    assert st.attributes["address"] == f"127.0.0.1:{port}"
    assert st.attributes["primary"] == f"127.0.0.1:{port}"
    await hass.config_entries.async_unload(entry.entry_id)
    srv.close()
