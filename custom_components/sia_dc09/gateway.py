"""Gateway: watches Home Assistant entities and forwards events to the ARC."""
from __future__ import annotations

import asyncio
import logging
import time
import uuid
from datetime import datetime, timedelta
from typing import Any

from homeassistant.components import persistent_notification
from homeassistant.const import STATE_OFF, STATE_ON, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import Event, HomeAssistant, State, callback
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import (
    async_call_later,
    async_track_state_change_event,
    async_track_time_interval,
)
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import (
    ARMED_STATES,
    CONF_ACCOUNT,
    CONF_CID_EVENT,
    CONF_INVERT,
    CONF_PANEL,
    CONF_PARTITION,
    CONF_PROTOCOL,
    CONF_REPORT_STARTUP,
    CONF_REPORT_UNAVAILABLE,
    CONF_SIA_ALARM,
    CONF_SIA_RESTORE,
    CONF_SUPERVISION,
    CONF_TEST_INTERVAL,
    CONF_TYPE,
    CONF_USERS,
    CONF_WALK_CODES,
    CONF_ZONE,
    CONF_ZONES,
    EV_ARM_AWAY,
    EV_ARM_STAY,
    EV_CANCEL,
    EV_DISARM,
    EV_STARTUP,
    EV_TEST,
    EV_WALK_END,
    EV_WALK_START,
    FIRE_TYPES,
    PANIC_TYPES,
    PROTO_SIA,
    SIGNAL_UPDATE,
    STAY_STATES,
    STORAGE_KEY,
    STORAGE_VERSION,
    PANEL_BURGLARY_TYPES,
    WALK_CODES_ALARM,
    WALK_CODES_TEST,
    WALK_MAX_MINUTES,
    ZONE_TYPES,
)
from .protocol import adm_cid_data, sia_dcs_data
from .transmitter import DC09Transmitter, SendResult

_LOGGER = logging.getLogger(__name__)
NOTIFY_ID = "sia_dc09_connection"
MAX_BACKOFF = 300


class SiaGateway:
    """Queue, supervision and entity tracking."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry_id: str,
        conf: dict[str, Any],
        tx: DC09Transmitter,
    ) -> None:
        self.hass = hass
        self.entry_id = entry_id
        self.signal = f"{SIGNAL_UPDATE}_{entry_id}"
        self.tx = tx
        self.transport: str = tx.transport
        self.account: str = conf[CONF_ACCOUNT]
        self.protocol: str = conf[CONF_PROTOCOL]
        self.partition: int = conf[CONF_PARTITION]
        self.supervision: int = conf[CONF_SUPERVISION]
        self.test_interval: int = conf[CONF_TEST_INTERVAL]
        self.panel: str | None = conf.get(CONF_PANEL)
        self.users: dict[str, int] = {
            str(k).lower(): int(v) for k, v in conf[CONF_USERS].items()
        }
        self.zones: list[dict] = conf[CONF_ZONES]
        self.zone_by_entity = {z["entity_id"]: z for z in self.zones}
        self.report_startup: bool = conf[CONF_REPORT_STARTUP]
        self.report_unavailable: bool = conf[CONF_REPORT_UNAVAILABLE]
        self.walk_codes: str = conf.get(CONF_WALK_CODES) or WALK_CODES_ALARM

        self._store: Store = Store(hass, STORAGE_VERSION, f"{STORAGE_KEY}.{entry_id}")
        self._queue: list[dict] = []
        self._seq = 0
        # Zones a trouble (unavailable) has been reported for; only these get a restore.
        self._trouble: set[int] = set()
        self._wake = asyncio.Event()
        self._task: asyncio.Task | None = None
        self._unsubs: list = []
        self._fail_count = 0
        self._next_null = 0.0
        self._heartbeat_requested = True  # first link test right away (sets status)
        self._alarmed_zones: list[int] = []
        self._was_armed: bool = False

        # Status shown by the entities
        self.connected: bool | None = None
        self.last_ack: datetime | None = None
        self.last_error: str | None = None
        self.last_event: str | None = None
        self.last_event_time: datetime | None = None
        # Who the alarm panel said changed the state, and the number sent.
        self.last_changed_by: str | None = None
        self.last_user: int | None = None
        self._warned_users: set[str] = set()
        self.active_path: str | None = None
        self.active_address: str | None = None

        # Walk test (gangtest): zones report test codes instead of alarms.
        self.walk_active: bool = False
        self.walk_until: datetime | None = None
        self.walk_zones: set[int] = set()
        self.walk_results: dict[int, str] = {}
        self.walk_mode: str = WALK_CODES_ALARM
        self._walk_restore: set[int] = set()
        self._walk_unsub = None

    # ------------------------------------------------------------------ lifecycle
    async def async_start(self) -> None:
        _LOGGER.info(
            "Sender til mottaker %s over %s, objektnummer %s",
            ", ".join(f"{ep.name} {ep.host}:{ep.port}" for ep in self.tx.endpoints),
            self.transport.upper(), self.account,
        )
        data = await self._store.async_load() or {}
        self._seq = int(data.get("seq", 0))
        self._queue = list(data.get("queue", []))
        self._trouble = {int(z) for z in data.get("trouble", [])}
        if self._queue:
            _LOGGER.warning("Resending %d queued alarm event(s) from storage", len(self._queue))

        self._task = self.hass.async_create_background_task(
            self._worker(), f"sia_dc09_worker_{self.entry_id}"
        )

        if self.panel:
            st = self.hass.states.get(self.panel)
            self._was_armed = bool(st and st.state in ARMED_STATES | {"triggered", "pending"})
            self._unsubs.append(
                async_track_state_change_event(self.hass, [self.panel], self._panel_changed)
            )
        if self.zones:
            self._unsubs.append(
                async_track_state_change_event(
                    self.hass, list(self.zone_by_entity), self._zone_changed
                )
            )
        if self.test_interval > 0:
            self._unsubs.append(
                async_track_time_interval(
                    self.hass, self._periodic_test, timedelta(seconds=self.test_interval)
                )
            )
        if self.report_startup:
            self.queue_event(*EV_STARTUP, zone=0, description="Home Assistant startet")

    async def async_stop(self, *_: Any) -> None:
        if self.walk_active:
            self.async_walk_stop("Home Assistant stoppet")
        for unsub in self._unsubs:
            unsub()
        self._unsubs.clear()
        if self._task:
            self._task.cancel()
            self._task = None
        await self._save()

    # ------------------------------------------------------------------ queue
    def queue_event(
        self,
        sia_code: str | None,
        cid_event: int | None,
        cid_qualifier: int = 1,
        *,
        zone: int = 0,
        partition: int | None = None,
        description: str = "",
    ) -> None:
        """Queue an event. Both codes may be given; the configured protocol decides."""
        if self.protocol == PROTO_SIA and not sia_code:
            raise ValueError("sia_code is required when protocol is SIA-DCS")
        if self.protocol != PROTO_SIA and cid_event is None:
            raise ValueError("cid_event is required when protocol is ADM-CID")
        item = {
            "uid": uuid.uuid4().hex,
            "sia": sia_code,
            "cid": cid_event,
            "q": cid_qualifier,
            "zone": zone,
            "part": self.partition if partition is None else partition,
            "desc": description or (sia_code or f"CID {cid_qualifier}{cid_event:03d}"),
            "created": dt_util.utcnow().isoformat(),
            "seq": None,
        }
        _LOGGER.info("Queued SIA DC-09 event: %s (zone %s)", item["desc"], zone)
        self._queue.append(item)
        self.hass.async_create_task(self._save())
        self._wake.set()
        self._notify()

    def _build_data(self, item: dict) -> str:
        if self.protocol == PROTO_SIA:
            if not item.get("sia"):
                raise ValueError("queued event has no SIA code")
            return sia_dcs_data(self.account, item["sia"], item["zone"], item["part"])
        if item.get("cid") is None:
            raise ValueError("queued event has no Contact ID code")
        return adm_cid_data(self.account, item["q"], item["cid"], item["zone"], item["part"])

    def _next_seq(self) -> int:
        self._seq = self._seq % 9999 + 1
        return self._seq

    async def _save(self) -> None:
        await self._store.async_save(self._data())

    def _data(self) -> dict:
        return {"seq": self._seq, "queue": self._queue, "trouble": sorted(self._trouble)}

    @property
    def queue_length(self) -> int:
        return len(self._queue)

    # ------------------------------------------------------------------ worker
    async def _worker(self) -> None:
        while True:
            try:
                await self._step()
            except asyncio.CancelledError:
                raise
            except Exception:  # noqa: BLE001 - worker must never die
                _LOGGER.exception("Unexpected error in SIA DC-09 worker")
                await asyncio.sleep(5)

    async def _step(self) -> None:
        if not self._queue:
            timeout = None
            if self._heartbeat_requested:
                timeout = 0.0
            elif self.supervision > 0:
                timeout = max(0.0, self._next_null - time.monotonic())
            if timeout is None or timeout > 0:
                try:
                    await asyncio.wait_for(self._wake.wait(), timeout)
                except asyncio.TimeoutError:
                    pass
            self._wake.clear()
            if not self._queue and (
                self._heartbeat_requested
                or (self.supervision > 0 and time.monotonic() >= self._next_null)
            ):
                self._heartbeat_requested = False
                await self._send_null()
            return

        item = self._queue[0]
        try:
            data = self._build_data(item)
        except ValueError as err:
            _LOGGER.error("Dropping event %s: %s", item.get("desc"), err)
            self._queue.pop(0)
            await self._save()
            return
        if item.get("seq") is None:
            item["seq"] = self._next_seq()
            await self._save()

        result = await self.tx.send(self.protocol, item["seq"], data)
        if result.ok:
            self._queue.pop(0)
            await self._save()
            self._fail_count = 0
            self._mark_ok(result, item["desc"])
            return
        if result.permanent:
            self._queue.pop(0)
            await self._save()
            self._mark_fail(result)
            persistent_notification.async_create(
                self.hass,
                f"Alarmsentralen avviste hendelsen «{item['desc']}»: {result.error}",
                title="SIA DC-09: hendelse avvist",
                notification_id=f"sia_dc09_rejected_{item['uid']}",
            )
            return

        self._mark_fail(result)
        self._fail_count += 1
        delay = min(MAX_BACKOFF, 5 * 2 ** min(self._fail_count, 6))
        _LOGGER.error(
            "Could not deliver '%s' to ARC (%s). %d event(s) queued, retrying in %ds",
            item["desc"], result.error, len(self._queue), delay,
        )
        await asyncio.sleep(delay)

    async def _send_null(self) -> None:
        seq = self._next_seq()
        self._store.async_delay_save(
            self._data, 30
        )
        result = await self.tx.send("NULL", seq, "", attempts=1)
        now = time.monotonic()
        if result.ok:
            self._mark_ok(result, None)
            self._next_null = now + self.supervision
        else:
            self._mark_fail(result)
            self._next_null = now + min(self.supervision, 30)

    # ------------------------------------------------------------------ status
    def _mark_ok(self, result: SendResult, desc: str | None) -> None:
        was_down = self.connected is False
        self.connected = True
        self.last_ack = dt_util.utcnow()
        self.last_error = None
        self.active_path = result.path
        self.active_address = result.address
        if desc:
            self.last_event = desc
            self.last_event_time = self.last_ack
        if self.supervision > 0:
            self._next_null = time.monotonic() + self.supervision
        if was_down:
            _LOGGER.warning("Connection to ARC restored via %s (%s)", result.path, result.address)
            persistent_notification.async_dismiss(self.hass, NOTIFY_ID)
        self._notify()

    def _mark_fail(self, result: SendResult) -> None:
        was_up = self.connected is not False
        self.connected = False
        self.last_error = result.error
        if was_up:
            persistent_notification.async_create(
                self.hass,
                f"Får ikke kontakt med alarmsentralen: {result.error}\n\n"
                "Hendelser holdes i kø og sendes når forbindelsen er tilbake.",
                title="SIA DC-09: forbindelse brutt",
                notification_id=NOTIFY_ID,
            )
        self._notify()

    @callback
    def _notify(self) -> None:
        async_dispatcher_send(self.hass, self.signal)

    @callback
    def request_heartbeat(self) -> None:
        """Send a NULL link test as soon as the queue is empty."""
        self._heartbeat_requested = True
        self._wake.set()

    # ------------------------------------------------------------------ tracking
    def _user_number(self, state: State) -> int:
        changed_by = state.attributes.get("changed_by")
        name = str(changed_by).strip() if changed_by is not None else ""
        self.last_changed_by = name or None
        if not name:
            number = 0
            if "" not in self._warned_users:
                self._warned_users.add("")
                _LOGGER.warning(
                    "Alarmpanelet %s oppga ingen bruker (changed_by er tom), så brukernummer 0 sendes. "
                    "I Alarmo oppgis bruker bare når noen slår inn en kode: slå på kode for til- og frakobling",
                    self.panel,
                )
        elif name.lower() in self.users:
            number = self.users[name.lower()]
        elif name.isdigit() and int(name) <= 999:
            number = int(name)
        else:
            number = 0
            if name.lower() not in self._warned_users:
                self._warned_users.add(name.lower())
                _LOGGER.warning(
                    "Ukjent bruker %r fra alarmpanelet, så brukernummer 0 sendes. Legg inn %s=<nummer> "
                    "under Konfigurer → Alarmpanel og brukere. Kjente navn: %s",
                    name, name, ", ".join(sorted(self.users)) or "ingen",
                )
        self.last_user = number
        return number

    def _triggered_zones(self, state: State) -> list[int]:
        """Burglary zones that triggered the panel.

        Fire, water and other 24 h zones are reported directly by the zone, so they
        never give a burglary alarm here. If only such zones triggered the panel,
        the list is empty. Zones in a running walk test are left out.
        """
        zones: list[int] = []
        other_known = False
        open_sensors = state.attributes.get("open_sensors") or {}
        for entity_id in open_sensors:
            zone = self.zone_by_entity.get(entity_id)
            if zone is None:
                continue
            if zone[CONF_TYPE] in PANEL_BURGLARY_TYPES:
                zones.append(zone[CONF_ZONE])
            else:
                other_known = True
        if not zones and not other_known:
            for z in self.zones:
                if z[CONF_TYPE] not in PANEL_BURGLARY_TYPES:
                    continue
                st = self.hass.states.get(z["entity_id"])
                if st and self._is_active(z, st.state):
                    zones.append(z[CONF_ZONE])
            if not zones:
                zones = [0]
        if self.walk_active:
            zones = [z for z in zones if int(z) not in self.walk_zones]
        return sorted(set(zones))

    @callback
    def _panel_changed(self, event: Event) -> None:
        old: State | None = event.data.get("old_state")
        new: State | None = event.data.get("new_state")
        if old is None or new is None:
            return
        o, n = old.state, new.state
        if o == n or STATE_UNAVAILABLE in (o, n) or STATE_UNKNOWN in (o, n):
            return
        if self.walk_active and (n in ARMED_STATES or n == "arming"):
            self.async_walk_stop("anlegget ble tilkoblet")
        user = self._user_number(new)
        name = new.attributes.get("changed_by") or "ukjent"

        if o == "triggered":
            had_burglary = bool(self._alarmed_zones)
            for zone in self._alarmed_zones:
                _, restore, cid = self._burglary_codes(zone)
                self.queue_event(restore, cid, 3, zone=zone, description=f"Innbrudd gjenopprettet sone {zone}")
            self._alarmed_zones = []
            if n == "disarmed" and had_burglary:
                self.queue_event(*EV_CANCEL, zone=user, description=f"Alarm avbrutt av {name} (bruker {user})")

        if n == "triggered":
            self._alarmed_zones = self._triggered_zones(new)
            for zone in self._alarmed_zones:
                alarm, _, cid = self._burglary_codes(zone)
                self.queue_event(alarm, cid, 1, zone=zone, description=f"Innbruddsalarm sone {zone}")
        elif n == "disarmed" and o in ARMED_STATES | {"triggered", "pending"}:
            # Only a real disarm: not when a 24 h zone (fire) triggered Alarmo while it was off.
            if self._was_armed:
                self.queue_event(*EV_DISARM, zone=user, description=f"Frakoblet av {name} (bruker {user})")
        elif n in ARMED_STATES and o not in ("triggered", "pending"):
            # From disarmed/arming, or a change between armed modes.
            ev = EV_ARM_STAY if n in STAY_STATES else EV_ARM_AWAY
            self.queue_event(*ev, zone=user, description=f"Tilkoblet ({n}) av {name} (bruker {user})")

        if n in ARMED_STATES:
            self._was_armed = True
        elif n == "disarmed":
            self._was_armed = False

    def _burglary_codes(self, num: int) -> tuple[str, str, int]:
        """SIA alarm/restore and Contact ID code for a burglary zone number."""
        for z in self.zones:
            if z[CONF_ZONE] == num and z[CONF_TYPE] in PANEL_BURGLARY_TYPES:
                alarm, restore, cid, *_ = self._codes(z)
                return alarm, restore, cid
        return "BA", "BH", 130

    @staticmethod
    def _is_active(zone: dict, state: str) -> bool:
        if zone[CONF_INVERT]:
            return state == STATE_OFF
        return state == STATE_ON

    def _codes(self, zone: dict) -> tuple[str, str, int, str, str, int]:
        base = ZONE_TYPES[zone[CONF_TYPE]]
        return (
            zone.get(CONF_SIA_ALARM) or base[0],
            zone.get(CONF_SIA_RESTORE) or base[1],
            zone.get(CONF_CID_EVENT) if zone.get(CONF_CID_EVENT) is not None else base[2],
            base[3],
            base[4],
            base[5],
        )

    @callback
    def _zone_changed(self, event: Event) -> None:
        entity_id = event.data["entity_id"]
        zone = self.zone_by_entity.get(entity_id)
        old: State | None = event.data.get("old_state")
        new: State | None = event.data.get("new_state")
        if zone is None or old is None or new is None or old.state == new.state:
            return
        o, n = old.state, new.state
        num = zone[CONF_ZONE]
        alarm, restore, cid, trouble, trouble_r, cid_t = self._codes(zone)

        if n == STATE_UNAVAILABLE:
            if self.report_unavailable and num not in self._trouble:
                self._trouble.add(num)
                self.queue_event(trouble, cid_t, 1, zone=num, description=f"Feil/utilgjengelig sone {num}")
            return
        if o == STATE_UNAVAILABLE and num in self._trouble:
            # Only restore a trouble that was actually reported (not after every restart).
            self._trouble.discard(num)
            self.queue_event(trouble_r, cid_t, 3, zone=num, description=f"Feil gjenopprettet sone {num}")

        if self.walk_active and num in self.walk_zones:
            was, now = self._is_active(zone, o), self._is_active(zone, n)
            if now and not was:
                self._walk_zone_tripped(zone)
            elif was and not now and int(num) in self._walk_restore:
                self._walk_restore.discard(int(num))
                _, restore, cid, *_ = self._codes(zone)
                self.queue_event(restore, cid, 3, zone=num, description=f"Gangtest gjenopprettet sone {num}")
            return  # handled by the walk test

        if zone[CONF_TYPE] in PANEL_BURGLARY_TYPES:
            return  # burglary is reported via the alarm panel (entry delay etc.)
        was, now = self._is_active(zone, o), self._is_active(zone, n)
        if now and not was:
            self.queue_event(alarm, cid, 1, zone=num, description=f"{zone[CONF_TYPE]} alarm sone {num}")
        elif was and not now and n != STATE_UNAVAILABLE:
            self.queue_event(restore, cid, 3, zone=num, description=f"{zone[CONF_TYPE]} gjenopprettet sone {num}")

    @callback
    def _periodic_test(self, _now: datetime) -> None:
        self.queue_event(*EV_TEST, zone=0, description="Periodisk testrapport")

    # ------------------------------------------------------------------ walk test
    def async_walk_start(
        self, minutes: int, zones: list[int] | None = None, codes: str | None = None
    ) -> None:
        """Start a walk test, like SATEL INTEGRA "zone test".

        Selected zones send test codes (BX/FX/TX, CID 611-615) instead of alarms,
        so the ARC can see each zone without an alarm being raised. Only allowed
        while the alarm panel is disarmed; arming ends the test.
        """
        if self.walk_active:
            raise ValueError("Gangtesten pågår allerede. Trykk «Stopp gangtest» først")
        if not 1 <= minutes <= WALK_MAX_MINUTES:
            raise ValueError(f"Varighet må være 1–{WALK_MAX_MINUTES} minutter")
        if self.panel:
            st = self.hass.states.get(self.panel)
            if st is not None and st.state not in ("disarmed", STATE_UNAVAILABLE, STATE_UNKNOWN):
                raise ValueError("Gangtest kan bare startes når alarmen er frakoblet")
        known = {int(z[CONF_ZONE]) for z in self.zones}
        if not known:
            raise ValueError("Ingen soner er satt opp")
        selected = {int(z) for z in zones} if zones else set(known)
        unknown = selected - known
        if unknown:
            raise ValueError(f"Ukjente soner: {', '.join(map(str, sorted(unknown)))}")
        mode = codes or self.walk_codes
        if mode not in (WALK_CODES_ALARM, WALK_CODES_TEST):
            raise ValueError(f"Ukjent kodevalg: {mode}")
        self.walk_active = True
        self.walk_mode = mode
        self.walk_zones = selected
        self.walk_results = {}
        self._walk_restore = set()
        self.walk_until = dt_util.utcnow() + timedelta(minutes=minutes)
        self._walk_unsub = async_call_later(self.hass, minutes * 60, self._walk_timeout)
        persistent_notification.async_dismiss(self.hass, self._walk_notify_id)
        self.queue_event(
            *EV_WALK_START, zone=0,
            description=(
                f"Gangtest startet, {minutes} min, soner {self._fmt(selected)}, "
                + ("alarmkoder" if mode == WALK_CODES_ALARM else "testkoder")
            ),
        )

    @callback
    def async_walk_stop(self, reason: str = "stoppet") -> None:
        if not self.walk_active:
            return
        if self._walk_unsub:
            self._walk_unsub()
            self._walk_unsub = None
        self.walk_active = False
        self.walk_until = None
        for num in sorted(self._walk_restore):
            # A zone still active at the end gets its restore, so the ARC is not left with an open alarm.
            zone = next((z for z in self.zones if int(z[CONF_ZONE]) == num), None)
            if zone is not None:
                _, restore, cid, *_ = self._codes(zone)
                self.queue_event(restore, cid, 3, zone=num, description=f"Gangtest gjenopprettet sone {num}")
        self._walk_restore = set()
        tested = set(self.walk_results)
        missing = self.walk_zones - tested
        self.queue_event(
            *EV_WALK_END, zone=0,
            description=f"Gangtest avsluttet ({reason}), testet {len(tested)} av {len(self.walk_zones)}",
        )
        lines = [f"Gangtesten ble avsluttet: {reason}.", ""]
        for z in sorted(self.walk_zones):
            name = self._zone_name(z)
            lines.append(f"- Sone {z} {name}: {'OK' if z in tested else 'IKKE TESTET'}")
        persistent_notification.async_create(
            self.hass, "\n".join(lines),
            title=f"Gangtest: {len(tested)} av {len(self.walk_zones)} soner testet",
            notification_id=self._walk_notify_id,
        )
        if missing:
            _LOGGER.warning("Gangtest: soner ikke testet: %s", self._fmt(missing))

    @callback
    def _walk_timeout(self, _now: datetime) -> None:
        self._walk_unsub = None
        self.async_walk_stop("tiden er ute")

    def _walk_zone_tripped(self, zone: dict) -> None:
        num = int(zone[CONF_ZONE])
        if num in self.walk_results:
            return  # each zone is reported once per test
        self.walk_results[num] = dt_util.now().isoformat(timespec="seconds")
        if self.walk_mode == WALK_CODES_ALARM:
            alarm, _, cid, *_ = self._codes(zone)
            self._walk_restore.add(num)
        else:
            alarm, cid = self._walk_codes(zone[CONF_TYPE])
        self.queue_event(alarm, cid, 1, zone=num, description=f"Gangtest sone {num} {self._zone_name(num)}")

    @staticmethod
    def _walk_codes(ztype: str) -> tuple[str, int]:
        if ztype in PANEL_BURGLARY_TYPES or ztype == "burglary_24h":
            return "BX", 613  # burglary test / intrusion zone walk tested
        if ztype in FIRE_TYPES:
            return "FX", 614  # fire test / fire zone walk tested
        if ztype == "gas":
            return "GX", 611
        if ztype in PANIC_TYPES:
            return "TX", 615  # panic zone walk tested
        return "TX", 611  # point tested OK

    def _zone_name(self, num: int) -> str:
        for z in self.zones:
            if int(z[CONF_ZONE]) == num:
                st = self.hass.states.get(z["entity_id"])
                return st.name if st else z["entity_id"]
        return ""

    @staticmethod
    def _fmt(zones: set[int]) -> str:
        return ", ".join(str(z) for z in sorted(zones)) or "-"

    @property
    def _walk_notify_id(self) -> str:
        return f"sia_dc09_walk_{self.entry_id}"
