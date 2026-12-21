"""Async DC-09 transmitter: TCP/UDP transport, ACK handling, retries and failover."""
from __future__ import annotations

import asyncio
import logging
from contextlib import suppress
from dataclasses import dataclass

from datetime import datetime, timezone

from .protocol import DC09Error, DC09Frame, build_frame, parse_frame

_LOGGER = logging.getLogger(__name__)

# An encrypted ACK must carry a timestamp within this many seconds of our
# clock, so an old ACK recorded on the network cannot be replayed.
ACK_MAX_SKEW = 120


@dataclass
class Endpoint:
    name: str
    host: str
    port: int


@dataclass
class SendResult:
    ok: bool
    permanent: bool = False
    error: str | None = None
    path: str | None = None
    address: str | None = None


class _UdpProtocol(asyncio.DatagramProtocol):
    def __init__(self, fut: asyncio.Future) -> None:
        self._fut = fut

    def datagram_received(self, data: bytes, addr) -> None:
        if not self._fut.done():
            self._fut.set_result(data)

    def error_received(self, exc: Exception) -> None:
        if not self._fut.done():
            self._fut.set_exception(exc)


class DC09Transmitter:
    """Sends one DC-09 message and waits for the receiver's ACK."""

    def __init__(
        self,
        *,
        account: str,
        prefix: str,
        receiver: str | None,
        key: bytes | None,
        transport: str,
        primary: Endpoint,
        backup: Endpoint | None,
        ack_timeout: float,
        retries: int,
    ) -> None:
        self.account = account
        self.prefix = prefix
        self.receiver = receiver
        self.key = key
        self.transport = transport
        self.endpoints = [primary] + ([backup] if backup else [])
        self.ack_timeout = ack_timeout
        self.retries = retries

    def _check_ack(self, resp: DC09Frame, seq: int) -> str | None:
        """Return None if the ACK is acceptable, else the reason it is rejected."""
        if resp.seq != seq:
            return f"wrong sequence {resp.seq} (sent {seq})"
        if resp.account and resp.account.upper() != self.account.upper():
            return f"wrong account {resp.account} (expected {self.account})"
        if self.key:
            # Only an encrypted ACK proves it came from someone holding the key.
            if not resp.encrypted:
                return "unencrypted ACK while encryption is enabled"
            if resp.timestamp is None:
                return "encrypted ACK without timestamp"
            skew = abs((resp.timestamp - datetime.now(timezone.utc)).total_seconds())
            if skew > ACK_MAX_SKEW:
                return (
                    f"ACK timestamp is {skew:.0f} s off (max {ACK_MAX_SKEW} s); "
                    "possible replay or wrong clock"
                )
        return None

    async def _exchange_tcp(self, ep: Endpoint, frame: bytes) -> bytes:
        reader, writer = await asyncio.wait_for(
            asyncio.open_connection(ep.host, ep.port), self.ack_timeout
        )
        try:
            writer.write(frame)
            await writer.drain()
            return await asyncio.wait_for(reader.readuntil(b"\r"), self.ack_timeout)
        finally:
            writer.close()
            with suppress(Exception):
                await writer.wait_closed()

    async def _exchange_udp(self, ep: Endpoint, frame: bytes) -> bytes:
        loop = asyncio.get_running_loop()
        fut: asyncio.Future = loop.create_future()
        transport, _ = await loop.create_datagram_endpoint(
            lambda: _UdpProtocol(fut), remote_addr=(ep.host, ep.port)
        )
        try:
            transport.sendto(frame)
            return await asyncio.wait_for(fut, self.ack_timeout)
        finally:
            transport.close()

    async def send(
        self, msg_id: str, seq: int, data: str, attempts: int | None = None
    ) -> SendResult:
        """Send a message, trying every endpoint `attempts` times."""
        attempts = attempts or self.retries
        last_error = "no endpoints"
        for ep in self.endpoints:
            for attempt in range(1, attempts + 1):
                # Rebuilt per attempt: fresh timestamp and random pad, same seq.
                frame = build_frame(
                    msg_id,
                    seq,
                    self.account,
                    prefix=self.prefix,
                    receiver=self.receiver,
                    data=data,
                    key=self.key,
                )
                _LOGGER.debug("TX %s #%d -> %s: %r", ep.name, attempt, ep.host, frame)
                try:
                    if self.transport == "udp":
                        raw = await self._exchange_udp(ep, frame)
                    else:
                        raw = await self._exchange_tcp(ep, frame)
                    _LOGGER.debug("RX %s: %r", ep.name, raw)
                    resp = parse_frame(raw, self.key)
                except (OSError, asyncio.TimeoutError, asyncio.IncompleteReadError) as err:
                    last_error = f"{ep.name}: {type(err).__name__} {err}".strip()
                except DC09Error as err:
                    last_error = f"{ep.name}: invalid response ({err})"
                else:
                    if resp.msg_id == "ACK":
                        problem = self._check_ack(resp, seq)
                        if problem is None:
                            return SendResult(ok=True, path=ep.name, address=f"{ep.host}:{ep.port}")
                        last_error = f"{ep.name}: ACK rejected - {problem}"
                    elif resp.msg_id == "NAK":
                        last_error = (
                            f"{ep.name}: NAK - receiver rejected timestamp; "
                            f"check the Home Assistant clock (receiver time {resp.timestamp})"
                        )
                    elif resp.msg_id == "DUH":
                        # DUH is never encrypted, so anyone on the path could forge it.
                        # Keep the event queued instead of dropping it.
                        last_error = (
                            f"{ep.name}: DUH - receiver does not understand the message "
                            "(check protocol, account, prefix and encryption)"
                        )
                    else:
                        last_error = f"{ep.name}: unexpected response {resp.msg_id}"
                _LOGGER.warning("SIA DC-09 attempt %d failed: %s", attempt, last_error)
                if attempt < attempts:
                    await asyncio.sleep(1)
        return SendResult(ok=False, error=last_error)
