"""Protocol tests. Run with: python3 -m pytest tests/"""
import asyncio
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "custom_components"))

from sia_dc09.protocol import (  # noqa: E402
    DC09Error,
    adm_cid_data,
    build_frame,
    crc16,
    parse_frame,
    parse_key,
    sia_dcs_data,
)
from sia_dc09.transmitter import DC09Transmitter, Endpoint  # noqa: E402

KEY = parse_key("0123456789ABCDEF")


def test_crc_reference_vector():
    assert crc16(b"123456789") == 0xBB3D  # CRC-16/ARC check value


def test_plain_roundtrip():
    frame = build_frame("SIA-DCS", 12, "1234", prefix="0", receiver="1",
                        data=sia_dcs_data("1234", "BA", 1, 1))
    assert frame.startswith(b"\n") and frame.endswith(b"\r")
    f = parse_frame(frame)
    assert (f.msg_id, f.seq, f.account, f.receiver, f.prefix) == ("SIA-DCS", 12, "1234", "1", "0")
    assert f.data == "#1234|Nri1/BA001"
    assert f.timestamp is not None


def test_encrypted_roundtrip():
    frame = build_frame("ADM-CID", 9999, "ABC123", data=adm_cid_data("ABC123", 1, 130, 5, 1), key=KEY)
    assert b'"*ADM-CID"' in frame
    f = parse_frame(frame, KEY)
    assert f.encrypted and f.data == "#ABC123|1130 01 005"


def test_bad_crc_rejected():
    frame = bytearray(build_frame("NULL", 1, "1234"))
    frame[1] = ord("0") if frame[1] != ord("0") else ord("1")
    with pytest.raises(DC09Error):
        parse_frame(bytes(frame))


def test_key_lengths():
    assert len(parse_key("00" * 32, "hex")) == 32
    with pytest.raises(ValueError):
        parse_key("short")


@pytest.mark.parametrize("key", [None, KEY])
def test_transmitter_against_local_receiver(key):
    async def run():
        received = []

        async def server(reader, writer):
            raw = await reader.readuntil(b"\r")
            f = parse_frame(raw, key)
            received.append(f)
            writer.write(build_frame("ACK", f.seq, f.account, prefix=f.prefix,
                                     key=key if f.encrypted else None, timestamp=False))
            await writer.drain()
            writer.close()

        srv = await asyncio.start_server(server, "127.0.0.1", 0)
        port = srv.sockets[0].getsockname()[1]
        tx = DC09Transmitter(account="1234", prefix="0", receiver=None, key=key,
                             transport="tcp", primary=Endpoint("primary", "127.0.0.1", port),
                             backup=None, ack_timeout=2, retries=1)
        res = await tx.send("SIA-DCS", 42, sia_dcs_data("1234", "OP", 3, 1))
        srv.close()
        return res, received

    res, received = asyncio.run(run())
    assert res.ok and received[0].seq == 42 and received[0].data == "#1234|Nri1/OP003"


def test_failover_to_backup():
    async def run():
        async def server(reader, writer):
            f = parse_frame(await reader.readuntil(b"\r"))
            writer.write(build_frame("ACK", f.seq, f.account))
            await writer.drain()
            writer.close()

        srv = await asyncio.start_server(server, "127.0.0.1", 0)
        port = srv.sockets[0].getsockname()[1]
        tx = DC09Transmitter(account="1234", prefix="0", receiver=None, key=None,
                             transport="tcp", primary=Endpoint("primary", "127.0.0.1", 1),
                             backup=Endpoint("backup", "127.0.0.1", port),
                             ack_timeout=1, retries=1)
        res = await tx.send("NULL", 1, "")
        srv.close()
        return res

    res = asyncio.run(run())
    assert res.ok and res.path == "backup"


def _run_with_reply(reply_for, key):
    """Send one event to a local server that answers with reply_for(frame)."""
    async def run():
        async def server(reader, writer):
            f = parse_frame(await reader.readuntil(b"\r"), key)
            writer.write(reply_for(f))
            await writer.drain()
            writer.close()

        srv = await asyncio.start_server(server, "127.0.0.1", 0)
        port = srv.sockets[0].getsockname()[1]
        tx = DC09Transmitter(account="1234", prefix="0", receiver=None, key=key,
                             transport="tcp", primary=Endpoint("primary", "127.0.0.1", port),
                             backup=None, ack_timeout=2, retries=1)
        res = await tx.send("SIA-DCS", 7, sia_dcs_data("1234", "BA", 1, 1))
        srv.close()
        return res

    return asyncio.run(run())


def test_unencrypted_ack_rejected_when_key_set():
    res = _run_with_reply(lambda f: build_frame("ACK", f.seq, f.account), KEY)
    assert not res.ok and "unencrypted ACK" in res.error


def test_ack_with_wrong_account_rejected():
    res = _run_with_reply(lambda f: build_frame("ACK", f.seq, "9999", key=KEY), KEY)
    assert not res.ok and "wrong account" in res.error


def test_replayed_old_ack_rejected():
    from datetime import datetime, timedelta, timezone
    old = datetime.now(timezone.utc) - timedelta(minutes=10)
    res = _run_with_reply(lambda f: build_frame("ACK", f.seq, f.account, key=KEY, now=old), KEY)
    assert not res.ok and "possible replay" in res.error


def test_valid_encrypted_ack_accepted():
    res = _run_with_reply(lambda f: build_frame("ACK", f.seq, f.account, key=KEY), KEY)
    assert res.ok


def test_duh_does_not_drop_event():
    res = _run_with_reply(lambda f: build_frame("DUH", f.seq, f.account, timestamp=False), KEY)
    assert not res.ok and not res.permanent and "DUH" in res.error


def test_plain_ack_still_fine_without_encryption():
    res = _run_with_reply(lambda f: build_frame("ACK", f.seq, f.account), None)
    assert res.ok
