"""SIA DC-09 protocol helpers: framing, CRC-16, AES-CBC encryption and parsing.

This module has no Home Assistant imports so it can be unit tested and reused
by the standalone test receiver in tools/.

Frame layout (ANSI/SIA DC-09):
    <LF><crc 4 hex><0 + len 3 hex>"<id>"<seq 4 dec>[R<rcvr>]L<prefix>#<acct>[<data>]<timestamp><CR>

CRC (CRC-16/ARC) and length cover everything from the first quote up to and
including the timestamp. When encrypted, the id is prefixed with '*' and the
part after '[' is AES-CBC (zero IV) encrypted and hex encoded:
    plaintext = <random pad>|<data>]<timestamp>
"""
from __future__ import annotations

import re
import secrets
import string
from dataclasses import dataclass
from datetime import datetime, timezone

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

PAD_CHARS = string.ascii_letters + string.digits  # never | [ ]
TIMESTAMP_FORMAT = "_%H:%M:%S,%m-%d-%Y"


class DC09Error(Exception):
    """Raised when a frame cannot be parsed or validated."""


def crc16(data: bytes) -> int:
    """CRC-16/ARC (poly 0x8005 reflected, init 0) as used by SIA DC-09."""
    crc = 0
    for byte in data:
        crc ^= byte
        for _ in range(8):
            crc = (crc >> 1) ^ 0xA001 if crc & 1 else crc >> 1
    return crc


def make_timestamp(now: datetime | None = None) -> str:
    """Return a DC-09 timestamp in UTC, e.g. '_14:12:04,09-25-2026'."""
    now = now or datetime.now(timezone.utc)
    return now.astimezone(timezone.utc).strftime(TIMESTAMP_FORMAT)


def parse_key(key: str | None, key_format: str = "ascii") -> bytes | None:
    """Turn the configured key into AES key bytes (16, 24 or 32 bytes)."""
    if not key:
        return None
    raw = bytes.fromhex(key) if key_format == "hex" else key.encode("ascii")
    if len(raw) not in (16, 24, 32):
        raise ValueError(
            f"AES key must be 16, 24 or 32 bytes, got {len(raw)} "
            f"(key_format={key_format})"
        )
    return raw


def _cipher(key: bytes) -> Cipher:
    return Cipher(algorithms.AES(key), modes.CBC(b"\x00" * 16))


def encrypt_block(key: bytes, plain: str) -> str:
    raw = plain.encode("ascii")
    if len(raw) % 16:
        raise DC09Error("plaintext not padded to 16 bytes")
    enc = _cipher(key).encryptor()
    return (enc.update(raw) + enc.finalize()).hex().upper()


def decrypt_block(key: bytes, hexdata: str) -> str:
    try:
        raw = bytes.fromhex(hexdata)
    except ValueError as err:
        raise DC09Error(f"encrypted block is not hex: {err}") from err
    if len(raw) % 16:
        raise DC09Error("encrypted block length is not a multiple of 16")
    dec = _cipher(key).decryptor()
    try:
        return (dec.update(raw) + dec.finalize()).decode("ascii")
    except UnicodeDecodeError as err:
        raise DC09Error("decryption failed (wrong key?)") from err


def build_frame(
    msg_id: str,
    seq: int,
    account: str,
    *,
    prefix: str = "0",
    receiver: str | None = None,
    data: str = "",
    key: bytes | None = None,
    timestamp: bool = True,
    now: datetime | None = None,
) -> bytes:
    """Build a complete DC-09 frame including LF/CR.

    msg_id: 'SIA-DCS', 'ADM-CID', 'NULL', 'ACK', 'NAK' or 'DUH' (no '*').
    data:   content between the brackets, e.g. '#1234|Nri1/BA001'.
    """
    if not 0 <= seq <= 9999:
        raise ValueError("sequence must be 0-9999")
    star = "*" if key else ""
    header = f'"{star}{msg_id}"{seq:04d}'
    if receiver:
        header += f"R{receiver}"
    header += f"L{prefix}#{account}"
    stamp = make_timestamp(now) if (key or timestamp) else ""

    if key:
        body = f"|{data}]{stamp}"
        pad_len = 16 - (len(body) % 16)
        pad = "".join(secrets.choice(PAD_CHARS) for _ in range(pad_len))
        content = f"{header}[{encrypt_block(key, pad + body)}"
    else:
        content = f"{header}[{data}]{stamp}"

    crc = crc16(content.encode("ascii"))
    return f"\n{crc:04X}0{len(content):03X}{content}\r".encode("ascii")


_CONTENT_RE = re.compile(
    r'^"(?P<enc>\*)?(?P<id>[A-Z][A-Z\-]*)"'
    r"(?P<seq>\d{4})"
    r"(?:R(?P<rcv>[0-9A-Fa-f]{1,6}))?"
    r"(?:L(?P<pref>[0-9A-Fa-f]{1,6}))?"
    r"(?:#(?P<acct>[0-9A-Fa-f]{3,16}))?"
    r"(?:A\d+)?"
    r"\[(?P<rest>.*)$",
    re.DOTALL,
)
_TS_RE = re.compile(r"_\d{2}:\d{2}:\d{2},\d{2}-\d{2}-\d{4}$")


@dataclass
class DC09Frame:
    msg_id: str
    encrypted: bool
    seq: int
    receiver: str | None
    prefix: str | None
    account: str | None
    data: str
    timestamp: datetime | None


def parse_frame(raw: bytes, key: bytes | None = None) -> DC09Frame:
    """Parse and validate (CRC + length) a received DC-09 frame."""
    try:
        text = raw.decode("ascii").strip("\r\n\x00 ")
    except UnicodeDecodeError as err:
        raise DC09Error("frame is not ASCII") from err
    if len(text) < 9:
        raise DC09Error(f"frame too short: {text!r}")

    crc_field, len_field, content = text[0:4], text[4:8], text[8:]
    try:
        exp_crc, exp_len = int(crc_field, 16), int(len_field, 16)
    except ValueError as err:
        raise DC09Error(f"bad CRC/length field in {text!r}") from err
    if exp_len != len(content):
        raise DC09Error(f"length mismatch: header {exp_len}, actual {len(content)}")
    if crc16(content.encode("ascii")) != exp_crc:
        raise DC09Error("CRC mismatch")

    match = _CONTENT_RE.match(content)
    if not match:
        raise DC09Error(f"unrecognised frame content: {content!r}")

    encrypted = bool(match["enc"])
    rest = match["rest"]
    if encrypted:
        if not key:
            raise DC09Error("received encrypted frame but no key configured")
        plain = decrypt_block(key, rest)
        if "|" in plain:
            rest = plain.split("|", 1)[1]
        elif "]" in plain:
            # Some receivers pad ACKs with zeros and no '|' separator.
            rest = plain[plain.index("]"):]
        else:
            raise DC09Error("could not decrypt block (wrong key?)")

    if "]" in rest:
        data, tail = rest.rsplit("]", 1)
    else:
        data, tail = rest, ""
    ts = None
    tail = tail.strip()
    if tail and _TS_RE.match(tail):
        ts = datetime.strptime(tail, TIMESTAMP_FORMAT).replace(tzinfo=timezone.utc)

    return DC09Frame(
        msg_id=match["id"],
        encrypted=encrypted,
        seq=int(match["seq"]),
        receiver=match["rcv"],
        prefix=match["pref"],
        account=match["acct"],
        data=data,
        timestamp=ts,
    )


def sia_dcs_data(account: str, code: str, zone: int, partition: int) -> str:
    """Data block for SIA-DCS, e.g. '#1234|Nri1/BA001'."""
    return f"#{account}|Nri{partition}/{code}{zone:03d}"


def adm_cid_data(
    account: str, qualifier: int, event: int, zone: int, partition: int
) -> str:
    """Data block for ADM-CID (Contact ID), e.g. '#1234|1130 01 001'."""
    return f"#{account}|{qualifier}{event:03d} {partition:02d} {zone:03d}"
