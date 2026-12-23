#!/usr/bin/env python3
"""SIA DC-09 testmottak med nettside.

Tar imot ANSI/SIA DC-09 over TCP og UDP, viser hver melding på en nettside
og svarer slik du velger (ACK, ingen svar, NAK, DUH og feilsvar). Brukes til
å teste en sender, for eksempel integrasjonen sia_dc09, før den kobles til en
ekte alarmsentral.

Tolkingen av meldinger er skrevet på nytt her, uavhengig av senderens kode,
slik at feil som ville gått likt begge veier blir oppdaget.

Kjøres som tillegg i Home Assistant (leser /data/options.json) eller frittstående:
    pip install cryptography
    python3 testmottak.py --account 1234 --account 5678:0123456789ABCDEF
    (åpne http://localhost:8099)
"""
from __future__ import annotations

import argparse
import asyncio
import collections
import csv
import json
import logging
import os
import re
import secrets
import time
from datetime import datetime, timezone
from pathlib import Path

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

VERSION = "1.0.0"
LOG = logging.getLogger("testmottak")
INGRESS_IP = "172.30.32.2"

# --------------------------------------------------------------------------- koder
SIA_CODES = {
    "BA": "Innbrudd", "BH": "Innbrudd gjenopprettet", "BC": "Innbrudd avbrutt",
    "BR": "Innbrudd gjenopprettet", "BT": "Feil på innbruddssone", "BJ": "Feil på innbruddssone borte",
    "FA": "Brann", "FH": "Brann gjenopprettet", "FR": "Brann gjenopprettet",
    "FT": "Feil på brannsone", "FJ": "Feil på brannsone borte",
    "PA": "Panikk/overfall", "PH": "Panikk gjenopprettet", "PR": "Panikk gjenopprettet",
    "HA": "Overfall (stille)", "HH": "Overfall gjenopprettet",
    "MA": "Medisinsk", "MH": "Medisinsk gjenopprettet",
    "WA": "Vannlekkasje", "WH": "Vannlekkasje gjenopprettet",
    "GA": "Gass", "GH": "Gass gjenopprettet",
    "TA": "Sabotasje", "TR": "Sabotasje gjenopprettet",
    "ZA": "Frost", "ZH": "Frost gjenopprettet", "KA": "Varme", "KH": "Varme gjenopprettet",
    "AT": "Strømbrudd", "AR": "Strøm tilbake", "YT": "Lavt batteri", "YR": "Batteri OK",
    "UT": "Sonefeil", "UJ": "Sonefeil borte",
    "CL": "Tilkoblet", "NL": "Tilkoblet hjemme", "OP": "Frakoblet", "CG": "Område tilkoblet", "OG": "Område frakoblet",
    "RP": "Testrapport", "RX": "Manuell test", "RR": "Oppstart",
    "TS": "Gangtest startet", "TE": "Gangtest avsluttet",
    "BX": "Gangtest innbruddssone", "FX": "Gangtest brannsone", "GX": "Gangtest gassone",
    "TX": "Gangtest sone",
}
CID_CODES = {
    100: "Medisinsk", 110: "Brann", 120: "Panikk/overfall", 121: "Tvang", 122: "Overfall (stille)",
    130: "Innbrudd", 131: "Innbrudd perimeter", 132: "Innbrudd innvendig", 134: "Innbrudd inngang/utgang",
    137: "Sabotasje", 144: "Sabotasje sensor", 151: "Gass", 154: "Vannlekkasje", 158: "Varme", 159: "Frost",
    301: "Strømbrudd", 302: "Lavt batteri", 305: "Oppstart", 373: "Feil på brannsone",
    380: "Sonefeil", 401: "Til-/frakobling", 406: "Alarm avbrutt", 441: "Tilkoblet hjemme",
    602: "Testrapport", 603: "Testrapport",
    111: "Brann røyk", 114: "Brann varme", 123: "Panikk (hørbar)", 133: "Innbrudd 24 t", 135: "Innbrudd dag/natt",
    607: "Gangtest", 611: "Gangtest sone OK", 613: "Gangtest innbruddssone",
    614: "Gangtest brannsone", 615: "Gangtest panikksone",
}


def describe_sia(code: str) -> str:
    return SIA_CODES.get(code, f"Ukjent SIA-kode {code}")


def describe_cid(q: int, ev: int) -> str:
    base = CID_CODES.get(ev, f"Ukjent CID {ev:03d}")
    if ev == 401:
        return "Frakoblet" if q == 1 else "Tilkoblet"
    if ev == 441:
        return "Frakoblet (hjemme)" if q == 1 else "Tilkoblet hjemme"
    if q == 3:
        return f"{base} gjenopprettet"
    if q == 6:
        return f"{base} (tidligere rapportert)"
    return base


# --------------------------------------------------------------------------- protokoll
def crc16_arc(data: bytes) -> int:
    """CRC-16/ARC, tabellbasert (ulik implementasjon fra senderen)."""
    table = []
    for i in range(256):
        c = i
        for _ in range(8):
            c = (c >> 1) ^ 0xA001 if c & 1 else c >> 1
        table.append(c)
    crc = 0
    for byte in data:
        crc = (crc >> 8) ^ table[(crc ^ byte) & 0xFF]
    return crc


def utc_stamp(dt: datetime | None = None) -> str:
    dt = (dt or datetime.now(timezone.utc)).astimezone(timezone.utc)
    return "_" + dt.strftime("%H:%M:%S,%m-%d-%Y")


def aes(key: bytes):
    return Cipher(algorithms.AES(key), modes.CBC(bytes(16)))


class FrameError(Exception):
    pass


HEADER = re.compile(
    r'^"(?P<star>\*?)(?P<id>[A-Z][A-Z-]*)"(?P<seq>\d{4})'
    r"(?:R(?P<r>[0-9A-Fa-f]{1,6}))?(?:L(?P<l>[0-9A-Fa-f]{1,6}))?"
    r"(?:#(?P<acct>[0-9A-Fa-f]{3,16}))?\[(?P<body>.*)$",
    re.S,
)
STAMP = re.compile(r"_(\d{2}):(\d{2}):(\d{2}),(\d{2})-(\d{2})-(\d{4})$")


def parse(raw: bytes, keys: dict[str, bytes]) -> dict:
    """Tolker én ramme. keys: kontonummer (store bokstaver) -> AES-nøkkel."""
    try:
        text = raw.decode("ascii")
    except UnicodeDecodeError as err:
        raise FrameError("ikke ASCII") from err
    if not text.startswith("\n") or not text.endswith("\r"):
        raise FrameError("mangler LF i starten eller CR på slutten")
    text = text[1:-1]
    if len(text) < 9:
        raise FrameError("for kort")
    crc_txt, len_txt, content = text[:4], text[4:8], text[8:]
    if not re.fullmatch(r"[0-9A-Fa-f]{4}", crc_txt) or not re.fullmatch(r"0[0-9A-Fa-f]{3}", len_txt):
        raise FrameError(f"ugyldig CRC- eller lengdefelt {crc_txt}{len_txt}")
    if int(len_txt, 16) != len(content):
        raise FrameError(f"feil lengde: oppgitt {int(len_txt, 16)}, faktisk {len(content)}")
    calc = crc16_arc(content.encode("ascii"))
    if calc != int(crc_txt, 16):
        raise FrameError(f"feil CRC: oppgitt {crc_txt.upper()}, beregnet {calc:04X}")
    m = HEADER.match(content)
    if not m:
        raise FrameError("ukjent oppbygging av meldingen")
    acct = (m["acct"] or "").upper()
    msg = {
        "id": m["id"], "encrypted": bool(m["star"]), "seq": int(m["seq"]),
        "receiver": m["r"], "prefix": m["l"], "account": acct,
        "data": "", "timestamp": None, "raw": content,
    }
    body = m["body"]
    if msg["encrypted"]:
        key = keys.get(acct)
        if not key:
            raise FrameError(f"kryptert melding, men ingen nøkkel for konto {acct or '(mangler)'}")
        try:
            blob = bytes.fromhex(body)
        except ValueError as err:
            raise FrameError("kryptert del er ikke hex") from err
        if not blob or len(blob) % 16:
            raise FrameError("kryptert del er ikke hele blokker på 16 byte")
        d = aes(key).decryptor()
        plain = d.update(blob) + d.finalize()
        try:
            plain_txt = plain.decode("ascii")
        except UnicodeDecodeError as err:
            raise FrameError("dekryptering ga ugyldig tekst (feil nøkkel?)") from err
        if "|" not in plain_txt:
            raise FrameError("fant ikke skilletegnet | etter fyll (feil nøkkel?)")
        body = plain_txt.split("|", 1)[1]
    close = body.rfind("]")
    if close < 0:
        raise FrameError("mangler ] etter datablokken")
    msg["data"], tail = body[:close], body[close + 1:]
    if tail:
        ts = STAMP.match(tail)
        if not ts:
            raise FrameError(f"ugyldig tidsstempel {tail!r}")
        hh, mi, ss, mo, dd, yy = map(int, ts.groups())
        msg["timestamp"] = datetime(yy, mo, dd, hh, mi, ss, tzinfo=timezone.utc)
    elif msg["encrypted"]:
        raise FrameError("kryptert melding uten tidsstempel")
    return msg


def decode_events(msg: dict) -> list[dict]:
    """Gjør datablokken om til hendelser med beskrivelse."""
    data = msg["data"]
    if msg["id"] == "NULL":
        return [{"code": "NULL", "text": "Linjetest", "zone": "", "area": ""}]
    payload = data.split("|", 1)[1] if data.startswith("#") and "|" in data else data
    if msg["id"] == "SIA-DCS":
        out, area = [], ""
        m = re.match(r"^N?(?:ri(\d+))?/?(.*)$", payload)
        rest = m.group(2) if m else payload
        if m and m.group(1):
            area = m.group(1)
        for part in [p for p in rest.split("/") if p]:
            if part.startswith("ri"):
                area = part[2:]
                continue
            em = re.match(r"^([A-Z]{2})(\d*)", part)
            if em:
                out.append({"code": em[1], "text": describe_sia(em[1]), "zone": em[2], "area": area})
            else:
                out.append({"code": "?", "text": f"Kunne ikke tolke {part!r}", "zone": "", "area": area})
        return out or [{"code": "?", "text": f"Tom SIA-data {data!r}", "zone": "", "area": ""}]
    if msg["id"] == "ADM-CID":
        cm = re.match(r"^([136])(\d{3}) (\d{2}) (\d{3})$", payload)
        if not cm:
            return [{"code": "?", "text": f"Kunne ikke tolke Contact ID {payload!r}", "zone": "", "area": ""}]
        q, ev, area, zone = int(cm[1]), int(cm[2]), cm[3], cm[4]
        return [{"code": f"{q}{ev:03d}", "text": describe_cid(q, ev), "zone": zone, "area": area}]
    return [{"code": "?", "text": f"Ukjent meldingstype {msg['id']}", "zone": "", "area": ""}]


def build(msg_id: str, seq: int, msg: dict, key: bytes | None, stamp: str | None) -> bytes:
    head = f"{seq:04d}"
    if msg.get("receiver"):
        head += "R" + msg["receiver"]
    head += "L" + (msg.get("prefix") or "0")
    if msg.get("account"):
        head += "#" + msg["account"]
    if key:
        plain = "]" + (stamp or utc_stamp())
        pad_len = 16 - ((len(plain) + 1) % 16)
        pad = "".join(secrets.choice("ABCDEFGHJKLMNPQRSTUVWXYZ0123456789") for _ in range(pad_len))
        e = aes(key).encryptor()
        hexdata = (e.update((pad + "|" + plain).encode()) + e.finalize()).hex().upper()
        content = f'"*{msg_id}"{head}[{hexdata}'
    else:
        content = f'"{msg_id}"{head}[]' + (stamp or "")
    return f"\n{crc16_arc(content.encode()):04X}0{len(content):03X}{content}\r".encode()


def build_nak() -> bytes:
    content = f'"NAK"0000R0L0A0[]{utc_stamp()}'
    return f"\n{crc16_arc(content.encode()):04X}0{len(content):03X}{content}\r".encode()


# --------------------------------------------------------------------------- mottaket
MODES = {
    "ack": "Normal kvittering (ACK)",
    "none": "Ikke svar",
    "delay": "Forsinket ACK",
    "nak": "Svar med NAK (tidsstempel avvist)",
    "duh": "Svar med DUH (forstår ikke)",
    "plain_ack": "Ukryptert ACK på kryptert melding",
    "wrong_seq": "ACK med feil sekvensnummer",
    "old_ack": "ACK med 10 minutter gammelt tidsstempel",
}


class Receiver:
    def __init__(self, accounts: dict[str, bytes | None], supervision: int, skew_future: int,
                 skew_past: int, data_dir: Path) -> None:
        self.accounts = accounts
        self.keys = {a: k for a, k in accounts.items() if k}
        self.supervision = supervision
        self.skew_future, self.skew_past = skew_future, skew_past
        self.mode, self.delay = "ack", 15
        self.events: collections.deque = collections.deque(maxlen=1000)
        self.last_seen: dict[str, float] = {}
        self.line_down: set[str] = set()
        self.counter = 0
        self.started = time.time()
        self.csv_path = data_dir / "hendelser.csv"
        data_dir.mkdir(parents=True, exist_ok=True)

    def record(self, **ev) -> None:
        self.counter += 1
        ev = {"n": self.counter, "time": datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S"), **ev}
        self.events.appendleft(ev)
        new = not self.csv_path.exists()
        with self.csv_path.open("a", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=["n", "time", "source", "transport", "account", "type", "seq",
                                              "encrypted", "code", "text", "area", "zone", "skew", "reply",
                                              "status", "detail"], extrasaction="ignore")
            if new:
                w.writeheader()
            w.writerow(ev)

    async def handle(self, raw: bytes, source: str, transport: str) -> bytes | None:
        base = {"source": source, "transport": transport}
        try:
            msg = parse(raw, self.keys)
        except FrameError as err:
            self.record(**base, type="?", status="Avvist", detail=str(err), reply="Ingen", text="Ugyldig ramme")
            LOG.warning("Ugyldig ramme fra %s: %s (%r)", source, err, raw[:120])
            return None
        acct = msg["account"]
        known = not self.accounts or acct in self.accounts
        now = datetime.now(timezone.utc)
        skew = round((msg["timestamp"] - now).total_seconds()) if msg["timestamp"] else None
        events = decode_events(msg)
        status, detail = "OK", ""
        if not known:
            status, detail = "Ukjent konto", f"Konto {acct} er ikke satt opp i mottaket"
        elif acct in self.accounts and self.accounts[acct] and not msg["encrypted"]:
            status, detail = "Advarsel", "Ukryptert melding på en konto som har nøkkel"
        key = self.keys.get(acct) if msg["encrypted"] else None

        # svar
        reply_txt, reply = "Ingen", None
        if skew is not None and (skew > self.skew_future or skew < -self.skew_past):
            reply, reply_txt = build_nak(), "NAK (klokken avviker)"
            status, detail = "Avvist", f"Tidsstempel avviker {skew:+d} s (tillatt +{self.skew_future}/-{self.skew_past})"
        elif not known:
            reply, reply_txt = build("DUH", msg["seq"], msg, None, None), "DUH (ukjent konto)"
        else:
            mode = self.mode
            if mode == "none":
                reply_txt = "Ingen (valgt)"
            elif mode == "nak":
                reply, reply_txt = build_nak(), "NAK (valgt)"
            elif mode == "duh":
                reply, reply_txt = build("DUH", msg["seq"], msg, None, None), "DUH (valgt)"
            elif mode == "plain_ack":
                reply, reply_txt = build("ACK", msg["seq"], msg, None, None), "Ukryptert ACK (valgt)"
            elif mode == "wrong_seq":
                reply, reply_txt = build("ACK", (msg["seq"] % 9999) + 1, msg, key, utc_stamp() if key else None), "ACK med feil sekvens (valgt)"
            elif mode == "old_ack":
                old = utc_stamp(datetime.fromtimestamp(time.time() - 600, timezone.utc))
                reply, reply_txt = build("ACK", msg["seq"], msg, key, old), "ACK med gammelt tidsstempel (valgt)"
            else:
                if mode == "delay":
                    await asyncio.sleep(self.delay)
                    reply_txt = f"ACK etter {self.delay} s"
                else:
                    reply_txt = "ACK"
                reply = build("ACK", msg["seq"], msg, key, utc_stamp() if key else None)

        if status == "OK" and self.mode != "ack" and known:
            status, detail = "Testsvar", f"Mottaket svarte bevisst med: {MODES[self.mode]}"
        for ev in events:
            self.record(**base, account=acct, type=msg["id"], seq=msg["seq"], encrypted="ja" if msg["encrypted"] else "nei",
                        code=ev["code"], text=ev["text"], area=ev["area"], zone=ev["zone"],
                        skew="" if skew is None else skew, reply=reply_txt, status=status, detail=detail or msg["data"])
        if known and acct:
            self.last_seen[acct] = time.time()
            if acct in self.line_down:
                self.line_down.discard(acct)
                self.record(source="mottaket", transport="", account=acct, type="Overvåking", code="",
                            text="Linje gjenopprettet", status="OK", reply="")
        LOG.info("%s %s #%04d konto %s: %s -> %s", transport, msg["id"], msg["seq"], acct,
                 ", ".join(e["text"] for e in events), reply_txt)
        return reply

    async def supervise(self) -> None:
        while True:
            await asyncio.sleep(5)
            if self.supervision <= 0:
                continue
            now = time.time()
            for acct in list(self.accounts) or list(self.last_seen):
                last = self.last_seen.get(acct, self.started)
                if now - last > self.supervision and acct not in self.line_down:
                    self.line_down.add(acct)
                    self.record(source="mottaket", transport="", account=acct, type="Overvåking", code="",
                                text="Linjebrudd", status="Alarm",
                                detail=f"Ingen melding på {int(now - last)} s (grense {self.supervision} s)", reply="")

    def state(self) -> dict:
        now = time.time()
        accounts = []
        for acct in sorted(set(self.accounts) | set(self.last_seen)):
            last = self.last_seen.get(acct)
            accounts.append({
                "account": acct, "encrypted": bool(self.accounts.get(acct)),
                "known": acct in self.accounts or not self.accounts,
                "last": None if last is None else int(now - last),
                "line": "Linjebrudd" if acct in self.line_down else ("OK" if last else "Venter"),
            })
        return {"version": VERSION, "mode": self.mode, "delay": self.delay, "modes": MODES,
                "supervision": self.supervision, "accounts": accounts, "events": list(self.events)[:300]}


# --------------------------------------------------------------------------- nett
class TcpConn:
    @staticmethod
    async def serve(rx: Receiver, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        peer = writer.get_extra_info("peername")
        src = f"{peer[0]}:{peer[1]}" if peer else "?"
        try:
            while True:
                try:
                    raw = await asyncio.wait_for(reader.readuntil(b"\r"), 120)
                except asyncio.LimitOverrunError:
                    break
                idx = raw.find(b"\n")
                raw = raw[idx:] if idx >= 0 else b"\n" + raw
                reply = await rx.handle(raw, src, "TCP")
                if reply:
                    writer.write(reply)
                    await writer.drain()
        except (asyncio.IncompleteReadError, asyncio.TimeoutError, ConnectionError):
            pass
        finally:
            writer.close()


class Udp(asyncio.DatagramProtocol):
    def __init__(self, rx: Receiver) -> None:
        self.rx = rx

    def connection_made(self, transport) -> None:
        self.transport = transport

    def datagram_received(self, data: bytes, addr) -> None:
        async def run() -> None:
            reply = await self.rx.handle(data, f"{addr[0]}:{addr[1]}", "UDP")
            if reply:
                self.transport.sendto(reply, addr)
        asyncio.ensure_future(run())


PAGE = (Path(__file__).parent / "index.html")


async def http(rx: Receiver, addon: bool, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
    peer = writer.get_extra_info("peername")
    try:
        head = await asyncio.wait_for(reader.readuntil(b"\r\n\r\n"), 10)
        lines = head.decode("latin-1").split("\r\n")
        method, path, _ = (lines[0].split(" ") + ["", "", ""])[:3]
        headers = {k.lower(): v.strip() for k, _, v in (l.partition(":") for l in lines[1:] if l)}
        body = b""
        if int(headers.get("content-length", 0) or 0):
            body = await reader.readexactly(min(int(headers["content-length"]), 10000))
        if addon and peer and peer[0] != INGRESS_IP:
            status, ctype, out = "403 Forbidden", "text/plain", b"Bare via Home Assistant"
        else:
            status, ctype, out = route(rx, method, path.split("?")[0], body)
        writer.write(f"HTTP/1.1 {status}\r\nContent-Type: {ctype}\r\nContent-Length: {len(out)}\r\n"
                     "Cache-Control: no-store\r\nConnection: close\r\n\r\n".encode() + out)
        await writer.drain()
    except Exception:  # noqa: BLE001
        pass
    finally:
        writer.close()


def route(rx: Receiver, method: str, path: str, body: bytes) -> tuple[str, str, bytes]:
    # Home Assistant ingress forwards paths relative to the add-on; only the last part matters.
    path = "/" + path.rstrip("/").rsplit("/", 1)[-1]
    if method == "GET" and path == "/state":
        return "200 OK", "application/json", json.dumps(rx.state()).encode()
    if method == "POST" and path == "/mode":
        try:
            data = json.loads(body or b"{}")
        except ValueError:
            return "400 Bad Request", "text/plain", b"ugyldig JSON"
        if data.get("mode") in MODES:
            rx.mode = data["mode"]
        if isinstance(data.get("delay"), (int, float)) and 1 <= data["delay"] <= 120:
            rx.delay = int(data["delay"])
        rx.record(source="nettside", transport="", type="Innstilling", text=f"Svarmodus: {MODES[rx.mode]}", status="OK", reply="")
        return "200 OK", "application/json", b'{"ok":true}'
    if method == "POST" and path == "/clear":
        rx.events.clear()
        return "200 OK", "application/json", b'{"ok":true}'
    if method == "GET" and path == "/hendelser.csv":
        data = rx.csv_path.read_bytes() if rx.csv_path.exists() else b""
        return "200 OK", "text/csv; charset=utf-8", data
    return "200 OK", "text/html; charset=utf-8", PAGE.read_bytes()


# --------------------------------------------------------------------------- oppstart
def parse_key(key: str, fmt: str) -> bytes:
    raw = bytes.fromhex(key) if fmt == "hex" else key.encode("ascii")
    if len(raw) not in (16, 24, 32):
        raise SystemExit(f"AES-nøkkel må være 16, 24 eller 32 byte, fikk {len(raw)} ({fmt})")
    return raw


def load_config() -> tuple[dict, bool]:
    opt = Path(os.environ.get("TESTMOTTAK_OPTIONS", "/data/options.json"))
    if opt.exists():
        cfg = json.loads(opt.read_text())
        cfg.setdefault("data_dir", str(opt.parent))
        return cfg, True
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--port", type=int, default=12000, help="port for DC-09, TCP og UDP (standard 12000)")
    p.add_argument("--web-port", type=int, default=8099, help="port for nettsiden (standard 8099)")
    p.add_argument("--account", action="append", default=[],
                   help="konto, eller konto:nøkkel, eller konto:nøkkel:hex. Kan gjentas. Uten konto godtas alle")
    p.add_argument("--supervision", type=int, default=300, help="sekunder uten melding før linjebrudd (0 = av)")
    p.add_argument("--data-dir", default=str(Path.cwd() / "testmottak-data"))
    a = p.parse_args()
    accounts = []
    for item in a.account:
        parts = item.split(":")
        accounts.append({"account": parts[0], "key": parts[1] if len(parts) > 1 else "",
                         "key_format": parts[2] if len(parts) > 2 else "ascii"})
    return {"port": a.port, "web_port": a.web_port, "accounts": accounts, "supervision_timeout": a.supervision,
            "max_skew_future": 20, "max_skew_past": 40, "data_dir": a.data_dir}, False


async def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    cfg, addon = load_config()
    accounts = {}
    for acc in cfg.get("accounts") or []:
        name = str(acc["account"]).strip().upper()
        if not re.fullmatch(r"[0-9A-F]{3,16}", name):
            raise SystemExit(f"Ugyldig konto {name!r}: 3-16 hex-tegn")
        accounts[name] = parse_key(acc["key"], acc.get("key_format", "ascii")) if acc.get("key") else None
    rx = Receiver(accounts, int(cfg.get("supervision_timeout", 300)), int(cfg.get("max_skew_future", 20)),
                  int(cfg.get("max_skew_past", 40)), Path(cfg.get("data_dir", "/data")))
    port = int(cfg.get("port", 12000))
    web = int(cfg.get("web_port", 8099))
    await asyncio.start_server(lambda r, w: TcpConn.serve(rx, r, w), "0.0.0.0", port)
    loop = asyncio.get_running_loop()
    await loop.create_datagram_endpoint(lambda: Udp(rx), local_addr=("0.0.0.0", port))
    await asyncio.start_server(lambda r, w: http(rx, addon, r, w), "0.0.0.0", web)
    LOG.info("SIA DC-09 testmottak %s: DC-09 på port %d (TCP og UDP), nettside på port %d, kontoer: %s",
             VERSION, port, web, ", ".join(f"{a}{' (AES)' if k else ''}" for a, k in accounts.items()) or "alle")
    rx.record(source="mottaket", transport="", type="Oppstart", text=f"Testmottak startet på port {port}", status="OK", reply="")
    await rx.supervise()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
