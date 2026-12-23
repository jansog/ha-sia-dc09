"""Constants for the SIA DC-09 transmitter."""
from __future__ import annotations

DOMAIN = "sia_dc09"
SIGNAL_UPDATE = f"{DOMAIN}_update"
STORAGE_KEY = f"{DOMAIN}.queue"
STORAGE_VERSION = 1

CONF_ACCOUNT = "account"
CONF_RECEIVER = "receiver"
CONF_PREFIX = "line_prefix"
CONF_PROTOCOL = "protocol"
CONF_KEY = "encryption_key"
CONF_KEY_FORMAT = "key_format"
CONF_TRANSPORT = "transport"
CONF_PRIMARY = "primary"
CONF_BACKUP = "backup"
CONF_ACK_TIMEOUT = "ack_timeout"
CONF_RETRIES = "retries"
CONF_SUPERVISION = "supervision_interval"
CONF_TEST_INTERVAL = "test_report_interval"
CONF_PARTITION = "partition"
CONF_PANEL = "alarm_panel"
CONF_USERS = "users"
CONF_ZONES = "zones"
CONF_ZONE = "zone"
CONF_TYPE = "type"
CONF_INVERT = "invert"
CONF_SIA_ALARM = "sia_alarm"
CONF_SIA_RESTORE = "sia_restore"
CONF_CID_EVENT = "cid_event"
CONF_REPORT_STARTUP = "report_startup"
CONF_REPORT_UNAVAILABLE = "report_unavailable"
CONF_WALK_CODES = "walk_codes"
WALK_CODES_ALARM = "alarm"  # the zone's normal alarm/restore codes (ARC puts object in test)
WALK_CODES_TEST = "test"  # test codes BX/FX/TX, CID 611-615

PROTO_SIA = "SIA-DCS"
PROTO_CID = "ADM-CID"

# type: (SIA alarm, SIA restore, Contact ID event, SIA trouble, SIA trouble restore, CID trouble)
ZONE_TYPES: dict[str, tuple[str, str, int, str, str, int]] = {
    # Burglary types follow the Contact ID codes SATEL INTEGRA sends per zone type.
    "burglary": ("BA", "BH", 130, "BT", "BJ", 380),
    "entry_exit": ("BA", "BH", 134, "BT", "BJ", 380),
    "interior": ("BA", "BH", 132, "BT", "BJ", 380),
    "perimeter": ("BA", "BH", 131, "BT", "BJ", 380),
    "day_night": ("BA", "BH", 135, "BT", "BJ", 380),
    "burglary_24h": ("BA", "BH", 133, "BT", "BJ", 380),
    "fire": ("FA", "FH", 110, "FT", "FJ", 373),
    "fire_smoke": ("FA", "FH", 111, "FT", "FJ", 373),
    "fire_heat": ("FA", "FH", 114, "FT", "FJ", 373),
    "panic": ("PA", "PH", 123, "UT", "UJ", 380),
    "panic_silent": ("PA", "PH", 122, "UT", "UJ", 380),
    "medical": ("MA", "MH", 100, "UT", "UJ", 380),
    "water": ("WA", "WH", 154, "UT", "UJ", 380),
    "gas": ("GA", "GH", 151, "UT", "UJ", 380),
    "tamper": ("TA", "TR", 137, "UT", "UJ", 380),
    "freeze": ("ZA", "ZH", 159, "UT", "UJ", 380),
    "heat": ("KA", "KH", 158, "UT", "UJ", 380),
    "ac_power": ("AT", "AR", 301, "UT", "UJ", 380),
    "low_battery": ("YT", "YR", 302, "UT", "UJ", 380),
    "custom": ("", "", 0, "UT", "UJ", 380),
}

# Zone types that are reported through the alarm panel (only when armed).
PANEL_BURGLARY_TYPES = {"burglary", "entry_exit", "interior", "perimeter", "day_night"}

# Panel events: (SIA code, CID event, CID qualifier)
EV_ARM_AWAY = ("CL", 401, 3)
EV_ARM_STAY = ("NL", 441, 3)
EV_DISARM = ("OP", 401, 1)
EV_CANCEL = ("BC", 406, 1)
EV_TEST = ("RP", 602, 1)
EV_STARTUP = ("RR", 305, 1)
# Walk test (gangtest), as SATEL INTEGRA "zone test": TS/TE and Contact ID 607 start/end.
EV_WALK_START = ("TS", 607, 1)
EV_WALK_END = ("TE", 607, 3)
WALK_DEFAULT_MINUTES = 30
WALK_MAX_MINUTES = 50  # INTEGRA allows up to 50 minutes
FIRE_TYPES = {"fire", "fire_smoke", "fire_heat"}
PANIC_TYPES = {"panic", "panic_silent"}

ARMED_STATES = {
    "armed_away",
    "armed_home",
    "armed_night",
    "armed_vacation",
    "armed_custom_bypass",
}
STAY_STATES = {"armed_home", "armed_night"}

# Flat keys used by config entries (UI)
CONF_PRIMARY_HOST = "host"
CONF_PRIMARY_PORT = "port"
CONF_BACKUP_HOST = "backup_host"
CONF_BACKUP_PORT = "backup_port"
CONF_TEST_CONNECTION = "test_connection"
CONF_ENTRY_ID = "config_entry_id"

CONNECTION_KEYS = (
    CONF_PRIMARY_HOST,
    CONF_PRIMARY_PORT,
    CONF_BACKUP_HOST,
    CONF_BACKUP_PORT,
    CONF_TRANSPORT,
    CONF_PROTOCOL,
    CONF_ACCOUNT,
    CONF_RECEIVER,
    CONF_PREFIX,
    CONF_KEY,
    CONF_KEY_FORMAT,
)

DEFAULTS = {
    CONF_PRIMARY_PORT: 12000,
    CONF_TRANSPORT: "tcp",
    CONF_PROTOCOL: PROTO_SIA,
    CONF_PREFIX: "0",
    CONF_KEY_FORMAT: "ascii",
    CONF_ACK_TIMEOUT: 10,
    CONF_RETRIES: 3,
    CONF_SUPERVISION: 90,
    CONF_TEST_INTERVAL: 86400,
    CONF_PARTITION: 1,
    CONF_USERS: {},
    CONF_ZONES: [],
    CONF_REPORT_STARTUP: False,
    CONF_REPORT_UNAVAILABLE: True,
    CONF_WALK_CODES: WALK_CODES_ALARM,
}
