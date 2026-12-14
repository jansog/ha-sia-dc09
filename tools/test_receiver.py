#!/usr/bin/env python3
"""Minimal SIA DC-09 test receiver (TCP + UDP) for checking the gateway
before connecting it to a real alarm receiving centre.

    pip install cryptography
    python3 test_receiver.py --port 12000 [--key 0123456789abcdef] [--key-format ascii|hex]

Prints every received message and replies with ACK (or NAK if the timestamp
is more than +20/-40 seconds off, as a real ARC would).
"""
from __future__ import annotations

import argparse
import asyncio
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "custom_components" / "sia_dc09"))
from protocol import DC09Error, build_frame, parse_frame, parse_key  # noqa: E402


def handle(raw: bytes, key: bytes | None) -> bytes | None:
    try:
        f = parse_frame(raw, key)
    except DC09Error as err:
        print(f"!! invalid frame ({err}): {raw!r}")
        return None
    now = datetime.now(timezone.utc)
    stamp = f.timestamp.strftime("%H:%M:%S") if f.timestamp else "-"
    print(
        f"{now:%H:%M:%S}  {'*' if f.encrypted else ' '}{f.msg_id:<8} seq={f.seq:04d} "
        f"acct={f.account} L={f.prefix} R={f.receiver}  data=[{f.data}]  ts={stamp}"
    )
    if f.timestamp:
        skew = (f.timestamp - now).total_seconds()
        if skew > 20 or skew < -40:
            print(f"   -> NAK (clock skew {skew:.0f}s)")
            return build_frame("NAK", 0, "0", prefix="0", receiver="0", timestamp=True)
    return build_frame(
        "ACK",
        f.seq,
        f.account or "0",
        prefix=f.prefix or "0",
        receiver=f.receiver,
        key=key if f.encrypted else None,
        timestamp=f.encrypted,
    )


class Udp(asyncio.DatagramProtocol):
    def __init__(self, key):
        self.key = key

    def connection_made(self, transport):
        self.transport = transport

    def datagram_received(self, data, addr):
        reply = handle(data, self.key)
        if reply:
            self.transport.sendto(reply, addr)


async def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--host", default="0.0.0.0")
    p.add_argument("--port", type=int, default=12000)
    p.add_argument("--key")
    p.add_argument("--key-format", default="ascii", choices=["ascii", "hex"])
    a = p.parse_args()
    key = parse_key(a.key, a.key_format)

    async def tcp(reader, writer):
        try:
            while True:
                raw = await reader.readuntil(b"\r")
                reply = handle(raw, key)
                if reply:
                    writer.write(reply)
                    await writer.drain()
        except (asyncio.IncompleteReadError, ConnectionError):
            pass
        finally:
            writer.close()

    server = await asyncio.start_server(tcp, a.host, a.port)
    loop = asyncio.get_running_loop()
    await loop.create_datagram_endpoint(lambda: Udp(key), local_addr=(a.host, a.port))
    print(f"Listening on {a.host}:{a.port} (TCP+UDP), encryption {'on' if key else 'off'}")
    async with server:
        await server.serve_forever()


if __name__ == "__main__":
    asyncio.run(main())
