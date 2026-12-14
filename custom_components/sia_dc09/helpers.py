"""Shared helpers: merge entry data/options, build transmitter, validate settings."""
from __future__ import annotations

import re
from typing import Any

from .const import (
    CONF_ACCOUNT,
    CONF_ACK_TIMEOUT,
    CONF_BACKUP_HOST,
    CONF_BACKUP_PORT,
    CONF_CID_EVENT,
    CONF_KEY,
    CONF_KEY_FORMAT,
    CONF_PARTITION,
    CONF_PREFIX,
    CONF_PRIMARY_HOST,
    CONF_PRIMARY_PORT,
    CONF_RECEIVER,
    CONF_RETRIES,
    CONF_SUPERVISION,
    CONF_TEST_INTERVAL,
    CONF_TRANSPORT,
    CONF_ZONE,
    CONF_ZONES,
    DEFAULTS,
)
from .protocol import parse_key
from .transmitter import DC09Transmitter, Endpoint, SendResult

HEX_RE = re.compile(r"^[0-9A-Fa-f]+$")
INT_KEYS = (
    CONF_PRIMARY_PORT,
    CONF_BACKUP_PORT,
    CONF_RETRIES,
    CONF_SUPERVISION,
    CONF_TEST_INTERVAL,
    CONF_PARTITION,
)


def merged_conf(data: dict[str, Any], options: dict[str, Any]) -> dict[str, Any]:
    """Defaults < entry.data < entry.options, with numbers normalised."""
    conf = {**DEFAULTS, **data, **options}
    for key in INT_KEYS:
        if conf.get(key) is not None:
            conf[key] = int(conf[key])
    conf[CONF_ACK_TIMEOUT] = float(conf[CONF_ACK_TIMEOUT])
    conf[CONF_ACCOUNT] = str(conf[CONF_ACCOUNT]).upper()
    conf[CONF_PREFIX] = str(conf.get(CONF_PREFIX) or "0").upper()
    if conf.get(CONF_RECEIVER):
        conf[CONF_RECEIVER] = str(conf[CONF_RECEIVER]).upper()
    zones = []
    for z in conf.get(CONF_ZONES) or []:
        z = dict(z)
        z[CONF_ZONE] = int(z[CONF_ZONE])
        if z.get(CONF_CID_EVENT) is not None:
            z[CONF_CID_EVENT] = int(z[CONF_CID_EVENT])
        z.setdefault("type", "burglary")
        z.setdefault("invert", False)
        zones.append(z)
    conf[CONF_ZONES] = sorted(zones, key=lambda z: z[CONF_ZONE])
    return conf


def build_transmitter(conf: dict[str, Any]) -> DC09Transmitter:
    backup = None
    if conf.get(CONF_BACKUP_HOST):
        backup = Endpoint(
            "backup",
            conf[CONF_BACKUP_HOST],
            int(conf.get(CONF_BACKUP_PORT) or conf[CONF_PRIMARY_PORT]),
        )
    return DC09Transmitter(
        account=conf[CONF_ACCOUNT],
        prefix=conf[CONF_PREFIX],
        receiver=conf.get(CONF_RECEIVER) or None,
        key=parse_key(conf.get(CONF_KEY), conf[CONF_KEY_FORMAT]),
        transport=conf[CONF_TRANSPORT],
        primary=Endpoint("primary", conf[CONF_PRIMARY_HOST], int(conf[CONF_PRIMARY_PORT])),
        backup=backup,
        ack_timeout=float(conf[CONF_ACK_TIMEOUT]),
        retries=int(conf[CONF_RETRIES]),
    )


def validate_connection(user_input: dict[str, Any]) -> dict[str, str]:
    """Return {field: error_key} for the connection form."""
    errors: dict[str, str] = {}
    account = str(user_input.get(CONF_ACCOUNT, ""))
    if not (3 <= len(account) <= 16 and HEX_RE.match(account)):
        errors[CONF_ACCOUNT] = "invalid_account"
    receiver = user_input.get(CONF_RECEIVER)
    if receiver and not (len(receiver) <= 6 and HEX_RE.match(receiver)):
        errors[CONF_RECEIVER] = "invalid_hex"
    prefix = str(user_input.get(CONF_PREFIX, "0"))
    if not (1 <= len(prefix) <= 6 and HEX_RE.match(prefix)):
        errors[CONF_PREFIX] = "invalid_hex"
    if user_input.get(CONF_KEY):
        try:
            parse_key(user_input[CONF_KEY], user_input.get(CONF_KEY_FORMAT, "ascii"))
        except ValueError:
            errors[CONF_KEY] = "invalid_key"
    if user_input.get(CONF_BACKUP_PORT) and not user_input.get(CONF_BACKUP_HOST):
        errors[CONF_BACKUP_HOST] = "backup_host_missing"
    return errors


async def test_connection(conf: dict[str, Any]) -> SendResult:
    """Send one NULL message to every configured receiver and require ACK."""
    names = []
    for ep in build_transmitter(conf).endpoints:
        tx = build_transmitter(conf)
        tx.ack_timeout = min(tx.ack_timeout, 10)
        tx.endpoints = [ep]
        res = await tx.send("NULL", 9999, "", attempts=1)
        if not res.ok:
            return res
        names.append(ep.name)
    return SendResult(ok=True, path=", ".join(names))


def parse_users(text: str) -> dict[str, int]:
    """'Ola=1\\nKari: 2' -> {'Ola': 1, 'Kari': 2}. Raises ValueError."""
    users: dict[str, int] = {}
    for line in (text or "").replace(",", "\n").splitlines():
        line = line.strip()
        if not line:
            continue
        name, sep, num = line.replace(":", "=").rpartition("=")
        if not sep or not name.strip() or not num.strip().isdigit():
            raise ValueError(line)
        value = int(num)
        if value > 999:
            raise ValueError(line)
        users[name.strip()] = value
    return users


def format_users(users: dict[str, int]) -> str:
    return "\n".join(f"{name}={num}" for name, num in users.items())
