"""Endre og slette soner via Konfigurer-menyen."""
import pytest
from homeassistant import config_entries
from homeassistant.data_entry_flow import FlowResultType


@pytest.fixture(autouse=True)
def auto_enable(enable_custom_integrations):
    yield


async def _entry(hass):
    r = await hass.config_entries.flow.async_init("sia_dc09", context={"source": config_entries.SOURCE_USER})
    r = await hass.config_entries.flow.async_configure(r["flow_id"], {
        "host": "127.0.0.1", "port": 1, "transport": "tcp", "protocol": "SIA-DCS", "account": "1234",
        "line_prefix": "0", "key_format": "ascii", "test_connection": False})
    assert r["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    return r["result"]


async def _menu(hass, entry):
    r = await hass.config_entries.options.async_init(entry.entry_id)
    assert r["type"] is FlowResultType.MENU, r
    return r


async def _go(hass, r, step, data=None):
    r = await hass.config_entries.options.async_configure(r["flow_id"], {"next_step_id": step})
    if data is not None:
        assert r["type"] is FlowResultType.FORM, r
        r = await hass.config_entries.options.async_configure(r["flow_id"], data)
    return r


async def test_add_edit_delete(hass):
    hass.states.async_set("binary_sensor.a", "off")
    hass.states.async_set("binary_sensor.b", "off")
    entry = await _entry(hass)

    r = await _menu(hass, entry)
    r = await _go(hass, r, "zone_add", {"entity_id": "binary_sensor.a", "zone": 1, "type": "burglary", "invert": False})
    r = await _go(hass, r, "zone_add", {"entity_id": "binary_sensor.b", "zone": 2, "type": "fire", "invert": False})
    r = await _go(hass, r, "save")
    assert r["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert [z["zone"] for z in entry.options["zones"]] == [1, 2]

    # Endre sone 2: ny type og nytt nummer, i en NY flyt (slik brukeren gjør det)
    r = await _menu(hass, entry)
    assert "zone_select" in r["menu_options"], r["menu_options"]
    r = await hass.config_entries.options.async_configure(r["flow_id"], {"next_step_id": "zone_select"})
    print("SELECT FORM", r["type"], r.get("step_id"), r.get("data_schema").schema if r.get("data_schema") else None)
    r = await hass.config_entries.options.async_configure(r["flow_id"], {"zone_index": "zone_1"})
    print("EDIT FORM", r["type"], r.get("step_id"), r.get("errors"))
    assert r["type"] is FlowResultType.FORM and r["step_id"] == "zone_edit", r
    r = await hass.config_entries.options.async_configure(r["flow_id"], {
        "entity_id": "binary_sensor.b", "zone": 12, "type": "water", "invert": True, "delete": False})
    print("AFTER EDIT", r["type"], r.get("step_id"), r.get("errors"))
    assert r["type"] is FlowResultType.MENU, r
    r = await hass.config_entries.options.async_configure(r["flow_id"], {"next_step_id": "save"})
    assert r["type"] is FlowResultType.CREATE_ENTRY, r
    await hass.async_block_till_done()
    print("OPTIONS AFTER EDIT", entry.options["zones"])
    z = [z for z in entry.options["zones"] if z["entity_id"] == "binary_sensor.b"][0]
    assert z["zone"] == 12 and z["type"] == "water" and z["invert"] is True

    # Slett sone 1 i en ny flyt
    r = await _menu(hass, entry)
    r = await hass.config_entries.options.async_configure(r["flow_id"], {"next_step_id": "zone_select"})
    r = await hass.config_entries.options.async_configure(r["flow_id"], {"zone_index": "zone_0"})
    assert r["step_id"] == "zone_edit", r
    r = await hass.config_entries.options.async_configure(r["flow_id"], {
        "entity_id": "binary_sensor.a", "zone": 1, "type": "burglary", "invert": False, "delete": True})
    assert r["type"] is FlowResultType.MENU, r
    r = await hass.config_entries.options.async_configure(r["flow_id"], {"next_step_id": "save"})
    await hass.async_block_till_done()
    print("OPTIONS AFTER DELETE", entry.options["zones"])
    assert [z["entity_id"] for z in entry.options["zones"]] == ["binary_sensor.b"]


async def test_zone_select_rejects_bad_value(hass):
    hass.states.async_set("binary_sensor.a", "off")
    entry = await _entry(hass)
    r = await _menu(hass, entry)
    r = await _go(hass, r, "zone_add", {"entity_id": "binary_sensor.a", "zone": 1, "type": "burglary", "invert": False})
    r = await hass.config_entries.options.async_configure(r["flow_id"], {"next_step_id": "zone_select"})
    import voluptuous as vol
    with pytest.raises(Exception):
        await hass.config_entries.options.async_configure(r["flow_id"], {"zone_index": "0"})


async def test_zone_labels_readable(hass):
    from tests.test_integration import KEY, _create_via_ui, _receiver, _settle
    from sia_dc09.protocol import parse_key
    frames = []
    srv, port = await _receiver(frames, parse_key(KEY))
    hass.states.async_set("binary_sensor.door", "off", {"friendly_name": "Inngangsdør"})
    result = await _create_via_ui(hass, port, "SIA-DCS")
    entry = result["result"]
    await _settle(hass)
    r = await hass.config_entries.options.async_init(entry.entry_id)
    r = await hass.config_entries.options.async_configure(r["flow_id"], {"next_step_id": "zone_add"})
    r = await hass.config_entries.options.async_configure(
        r["flow_id"], {"entity_id": "binary_sensor.door", "zone": 1, "type": "entry_exit", "invert": False})
    r = await hass.config_entries.options.async_configure(r["flow_id"], {"next_step_id": "zone_select"})
    opts = r["data_schema"].schema["zone_index"].config["options"]
    assert opts[0]["label"].startswith("Sone 1: Inngangsdør – ")
    assert "entry_exit" not in opts[0]["label"]
    await hass.config_entries.async_unload(entry.entry_id)
    srv.close()
