"""Diagnostics download (AES key redacted)."""
from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import CONF_KEY, DOMAIN

TO_REDACT = {CONF_KEY}


async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry: ConfigEntry) -> dict[str, Any]:
    gw = hass.data.get(DOMAIN, {}).get(entry.entry_id)
    status = None
    if gw:
        status = {
            "connected": gw.connected,
            "active_path": gw.active_path,
            "active_address": gw.active_address,
            "last_ack": gw.last_ack.isoformat() if gw.last_ack else None,
            "last_error": gw.last_error,
            "last_event": gw.last_event,
            "last_changed_by": gw.last_changed_by,
            "last_user_number": gw.last_user,
            "known_users": sorted(gw.users),
            "queue": list(gw._queue),  # noqa: SLF001
        }
    return {
        "data": async_redact_data(dict(entry.data), TO_REDACT),
        "options": dict(entry.options),
        "status": status,
    }
