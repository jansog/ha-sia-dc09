"""Gangtest (walk test) som i SATEL INTEGRA."""
import pytest
from homeassistant.exceptions import HomeAssistantError

from tests.test_integration import KEY, _create_via_ui, _options, _receiver, _settle
from sia_dc09.protocol import parse_key


@pytest.fixture(autouse=True)
def auto_enable(enable_custom_integrations):
    yield


async def _setup(hass, protocol):
    frames = []
    srv, port = await _receiver(frames, parse_key(KEY))
    hass.states.async_set("alarm_control_panel.alarmo", "disarmed")
    for e in ("door", "pir", "smoke"):
        hass.states.async_set(f"binary_sensor.{e}", "off")
    result = await _create_via_ui(hass, port, protocol)
    entry = result["result"]
    await _settle(hass)
    await _options(hass, entry, [
        ("panel", {"alarm_panel": "alarm_control_panel.alarmo", "partition": 1,
                   "users": "Ola=2", "report_startup": False, "report_unavailable": False}),
        ("zone_add", {"entity_id": "binary_sensor.door", "zone": 1, "type": "entry_exit", "invert": False}),
        ("zone_add", {"entity_id": "binary_sensor.pir", "zone": 3, "type": "interior", "invert": False}),
        ("zone_add", {"entity_id": "binary_sensor.smoke", "zone": 6, "type": "fire_smoke", "invert": False}),
        ("save", None),
    ])
    await _settle(hass)
    frames.clear()
    return frames, srv, entry


def _walk_entity(hass):
    return [s for s in hass.states.async_all("binary_sensor") if "not_tested" in s.attributes][0]


async def test_walk_test_sia(hass):
    frames, srv, entry = await _setup(hass, "SIA-DCS")
    await hass.services.async_call("sia_dc09", "walk_test_start", {"duration": 5, "codes": "test"}, blocking=True)
    await hass.async_block_till_done()
    assert _walk_entity(hass).state == "on"
    # A second press while the test runs is refused and does not restart it.
    with pytest.raises(HomeAssistantError):
        await hass.services.async_call("sia_dc09", "walk_test_start", {"duration": 5}, blocking=True)

    for e in ("door", "pir", "smoke"):
        hass.states.async_set(f"binary_sensor.{e}", "on")
        hass.states.async_set(f"binary_sensor.{e}", "off")
    hass.states.async_set("binary_sensor.door", "on")  # second trip: not sent again
    hass.states.async_set("binary_sensor.door", "off")
    await hass.async_block_till_done()
    st = _walk_entity(hass)
    assert st.attributes["not_tested"] == []
    await hass.services.async_call("sia_dc09", "walk_test_stop", {}, blocking=True)
    await hass.async_block_till_done()
    await _settle(hass, frames, 5)

    events = [f.data for f in frames if f.msg_id != "NULL"]
    assert events == [
        "#1234|Nri1/TS000",
        "#1234|Nri1/BX001",
        "#1234|Nri1/BX003",
        "#1234|Nri1/FX006",
        "#1234|Nri1/TE000",
    ], events
    assert _walk_entity(hass).state == "off"
    await hass.config_entries.async_unload(entry.entry_id)
    srv.close()


async def test_walk_test_cid_and_arming_ends(hass):
    frames, srv, entry = await _setup(hass, "ADM-CID")
    await hass.services.async_call("sia_dc09", "walk_test_start", {"duration": 5, "zones": [6], "codes": "test"}, blocking=True)
    hass.states.async_set("binary_sensor.smoke", "on")
    hass.states.async_set("binary_sensor.door", "on")  # not in the test: normal handling (disarmed: nothing)
    hass.states.async_set("binary_sensor.smoke", "off")
    hass.states.async_set("binary_sensor.door", "off")
    # Arming ends the test.
    hass.states.async_set("alarm_control_panel.alarmo", "armed_away", {"changed_by": "Ola"})
    await hass.async_block_till_done()
    await _settle(hass, frames, 4)
    events = [f.data for f in frames if f.msg_id != "NULL"]
    assert events == [
        "#1234|1607 01 000",
        "#1234|1614 01 006",
        "#1234|3607 01 000",
        "#1234|3401 01 002",
    ], events
    # After the test, the smoke detector reports a real fire again.
    frames.clear()
    hass.states.async_set("binary_sensor.smoke", "on")
    await hass.async_block_till_done()
    await _settle(hass, frames, 1)
    assert [f.data for f in frames if f.msg_id != "NULL"] == ["#1234|1111 01 006"]
    await hass.config_entries.async_unload(entry.entry_id)
    srv.close()


async def test_walk_test_refused_when_armed(hass):
    frames, srv, entry = await _setup(hass, "SIA-DCS")
    hass.states.async_set("alarm_control_panel.alarmo", "armed_away", {"changed_by": "Ola"})
    await hass.async_block_till_done()
    with pytest.raises(HomeAssistantError):
        await hass.services.async_call("sia_dc09", "walk_test_start", {}, blocking=True)
    with pytest.raises(HomeAssistantError):
        hass.states.async_set("alarm_control_panel.alarmo", "disarmed", {"changed_by": "Ola"})
        await hass.async_block_till_done()
        await hass.services.async_call("sia_dc09", "walk_test_start", {"zones": [99]}, blocking=True)
    await hass.config_entries.async_unload(entry.entry_id)
    srv.close()


async def test_walk_test_alarm_codes(hass):
    """Standard: vanlige alarmkoder med gjenoppretting, én gang per sone."""
    frames, srv, entry = await _setup(hass, "SIA-DCS")
    await hass.services.async_call("sia_dc09", "walk_test_start", {"duration": 5}, blocking=True)
    assert _walk_entity(hass).attributes["codes"] == "alarm"
    hass.states.async_set("binary_sensor.door", "on")
    hass.states.async_set("binary_sensor.door", "off")
    hass.states.async_set("binary_sensor.door", "on")   # second trip: nothing more
    hass.states.async_set("binary_sensor.door", "off")
    hass.states.async_set("binary_sensor.smoke", "on")
    hass.states.async_set("binary_sensor.smoke", "off")
    hass.states.async_set("binary_sensor.pir", "on")    # still active when the test stops
    await hass.async_block_till_done()
    await hass.services.async_call("sia_dc09", "walk_test_stop", {}, blocking=True)
    await hass.async_block_till_done()
    await _settle(hass, frames, 8)
    events = [f.data for f in frames if f.msg_id != "NULL"]
    assert events == [
        "#1234|Nri1/TS000",
        "#1234|Nri1/BA001", "#1234|Nri1/BH001",
        "#1234|Nri1/FA006", "#1234|Nri1/FH006",
        "#1234|Nri1/BA003",
        "#1234|Nri1/BH003",
        "#1234|Nri1/TE000",
    ], events
    await hass.config_entries.async_unload(entry.entry_id)
    srv.close()


async def test_fire_triggers_alarmo_during_walk_test(hass):
    """Røykvarsleren utløser Alarmo (døgnsone) under gangtest: testen fortsetter,
    ingen innbrudd (BA), avbrutt (BC) eller frakoblet (OP) sendes."""
    frames, srv, entry = await _setup(hass, "SIA-DCS")
    await hass.services.async_call("sia_dc09", "walk_test_start", {"duration": 5}, blocking=True)
    hass.states.async_set("binary_sensor.smoke", "on")
    hass.states.async_set("alarm_control_panel.alarmo", "triggered",
                          {"open_sensors": {"binary_sensor.smoke": "on"}})
    hass.states.async_set("binary_sensor.smoke", "off")
    hass.states.async_set("alarm_control_panel.alarmo", "disarmed")
    await hass.async_block_till_done()
    assert _walk_entity(hass).state == "on"
    hass.states.async_set("binary_sensor.door", "on")
    hass.states.async_set("binary_sensor.door", "off")
    await hass.async_block_till_done()
    await hass.services.async_call("sia_dc09", "walk_test_stop", {}, blocking=True)
    await hass.async_block_till_done()
    await _settle(hass, frames, 6)
    events = [f.data for f in frames if f.msg_id != "NULL"]
    assert events == [
        "#1234|Nri1/TS000",
        "#1234|Nri1/FA006", "#1234|Nri1/FH006",
        "#1234|Nri1/BA001", "#1234|Nri1/BH001",
        "#1234|Nri1/TE000",
    ], events
    await hass.config_entries.async_unload(entry.entry_id)
    srv.close()


async def test_fire_triggers_alarmo_when_disarmed_no_burglary(hass):
    """Uten gangtest: brann som utløser Alarmo gir FA, men ikke BA, BC eller OP."""
    frames, srv, entry = await _setup(hass, "SIA-DCS")
    hass.states.async_set("binary_sensor.smoke", "on")
    hass.states.async_set("alarm_control_panel.alarmo", "triggered",
                          {"open_sensors": {"binary_sensor.smoke": "on"}})
    hass.states.async_set("binary_sensor.smoke", "off")
    hass.states.async_set("alarm_control_panel.alarmo", "disarmed")
    await hass.async_block_till_done()
    await _settle(hass, frames, 2)
    events = [f.data for f in frames if f.msg_id != "NULL"]
    assert events == ["#1234|Nri1/FA006", "#1234|Nri1/FH006"], events
    await hass.config_entries.async_unload(entry.entry_id)
    srv.close()
