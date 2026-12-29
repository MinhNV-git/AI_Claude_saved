"""Paths, settings, value checks and the database schema."""

import copy
import json
import os
import re
import secrets
from datetime import date, datetime, timedelta, timezone
from pathlib import Path


class LogError(Exception):
    """A problem the caller can fix. The message says how.

    `code` is stable, for callers that show their own text: "invalid",
    "not_found", "trashed", "stale" (it changed since it was read), "conflict"
    (a boss with higher priority decided otherwise), "unclear" (it may repeat
    earlier work), "running" (that work has started), "paused" or "too_early".
    """

    def __init__(self, message, code="invalid"):
        super().__init__(message)
        self.code = code


STATUSES = (
    "requested", "sourcing", "quoted", "confirmed",
    "ordered", "shipping", "delivered", "cancelled",
)
FINISHED = ("delivered", "cancelled")

DEFAULT_CONFIG = {
    "admins": [],
    "admin_message_max_age_hours": 24,
    "customer_group_pattern": r"^TrungViet_([^_]+)_",
    "reminders": {"customer_waiting_hours": 0.5, "shop_waiting_hours": 24},
}

# Finished orders are kept this long, then wait this long in the trash before
# the user may delete them for good.
KEEP_MONTHS = 6
TRASH_DAYS = 30

SCHEMA = """
CREATE TABLE customers (
    code TEXT PRIMARY KEY, name TEXT, created_at TEXT NOT NULL
);
CREATE TABLE customer_groups (
    name TEXT PRIMARY KEY,
    customer_code TEXT NOT NULL REFERENCES customers(code) ON DELETE CASCADE
);
CREATE TABLE orders (
    id TEXT PRIMARY KEY,
    customer_code TEXT NOT NULL REFERENCES customers(code),
    title TEXT NOT NULL, brief TEXT, status TEXT NOT NULL,
    total NUMERIC, currency TEXT, due_date TEXT,
    receiver_name TEXT, receiver_phone TEXT, receiver_address TEXT,
    created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
    finished_at TEXT, keep_from TEXT, trashed_at TEXT
);
CREATE TABLE items (
    id TEXT PRIMARY KEY,
    order_id TEXT NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    created_at TEXT NOT NULL
);
CREATE TABLE item_versions (
    id TEXT PRIMARY KEY,
    item_id TEXT NOT NULL REFERENCES items(id) ON DELETE CASCADE,
    version INTEGER NOT NULL, changes TEXT NOT NULL, quote TEXT,
    created_at TEXT NOT NULL, voided INTEGER NOT NULL DEFAULT 0,
    UNIQUE (item_id, version)
);
CREATE TABLE shops (
    id TEXT PRIMARY KEY, name TEXT NOT NULL, platform TEXT NOT NULL,
    link TEXT, note TEXT, created_at TEXT NOT NULL,
    UNIQUE (platform, name)
);
CREATE TABLE offers (
    id TEXT PRIMARY KEY,
    item_id TEXT REFERENCES items(id) ON DELETE SET NULL,
    shop_id TEXT NOT NULL REFERENCES shops(id),
    title TEXT NOT NULL, link TEXT, sku TEXT, variant TEXT,
    price NUMERIC NOT NULL, currency TEXT NOT NULL, price_tiers TEXT,
    min_quantity NUMERIC, ship_fee NUMERIC, note TEXT,
    created_at TEXT NOT NULL, voided INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE purchases (
    id TEXT PRIMARY KEY,
    order_id TEXT REFERENCES orders(id) ON DELETE SET NULL,
    item_id TEXT REFERENCES items(id) ON DELETE SET NULL,
    shop_id TEXT NOT NULL REFERENCES shops(id),
    site_order_no TEXT, price NUMERIC NOT NULL, quantity NUMERIC NOT NULL,
    currency TEXT NOT NULL, ship_fee NUMERIC, tracking_code TEXT,
    due_date TEXT, arrived_date TEXT, note TEXT,
    created_at TEXT NOT NULL, voided INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE messages (
    id TEXT PRIMARY KEY, party TEXT NOT NULL, direction TEXT NOT NULL,
    order_id TEXT REFERENCES orders(id) ON DELETE SET NULL,
    customer_code TEXT REFERENCES customers(code) ON DELETE CASCADE,
    shop_id TEXT REFERENCES shops(id), group_name TEXT,
    summary TEXT NOT NULL, quote TEXT,
    at TEXT NOT NULL, voided INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE issues (
    id TEXT PRIMARY KEY,
    order_id TEXT REFERENCES orders(id) ON DELETE CASCADE,
    summary TEXT NOT NULL, created_at TEXT NOT NULL,
    resolved_at TEXT, resolution TEXT, voided INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE admin_messages (
    id TEXT PRIMARY KEY, admin_id TEXT NOT NULL, chat TEXT NOT NULL,
    sent_at TEXT NOT NULL, words TEXT NOT NULL,
    UNIQUE (admin_id, chat, sent_at, words)
);
CREATE TABLE chat_reads (chat TEXT PRIMARY KEY, read_until TEXT NOT NULL);
CREATE TABLE decisions (
    id TEXT PRIMARY KEY, kind TEXT NOT NULL,
    order_id TEXT REFERENCES orders(id) ON DELETE CASCADE,
    item_id TEXT REFERENCES items(id) ON DELETE CASCADE,
    question TEXT NOT NULL, context TEXT, options TEXT NOT NULL,
    recommended INTEGER, params TEXT NOT NULL,
    status TEXT NOT NULL, revision INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL, expires_at TEXT,
    answered_by TEXT, answered_at TEXT, answer TEXT,
    chat TEXT, sent_at TEXT, quote TEXT, message_id TEXT REFERENCES admin_messages(id),
    replaced_by TEXT, started_at TEXT, finished_at TEXT, result TEXT
);
CREATE TABLE images (
    hash TEXT PRIMARY KEY, file TEXT NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE image_links (
    hash TEXT NOT NULL REFERENCES images(hash),
    owner_id TEXT NOT NULL, order_id TEXT, event_id TEXT NOT NULL,
    voided INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (hash, owner_id, event_id)
);
CREATE TABLE events (
    id TEXT PRIMARY KEY, seq INTEGER NOT NULL UNIQUE, ts TEXT NOT NULL,
    type TEXT NOT NULL, source TEXT NOT NULL,
    order_id TEXT REFERENCES orders(id) ON DELETE CASCADE,
    customer_code TEXT, ref TEXT, summary TEXT NOT NULL, data TEXT NOT NULL,
    voided INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE purged (
    order_id TEXT PRIMARY KEY, purged_at TEXT NOT NULL, purged_by TEXT NOT NULL
);
CREATE TABLE state (key TEXT PRIMARY KEY, value TEXT);
CREATE INDEX events_order ON events(order_id, seq);
CREATE INDEX messages_order ON messages(order_id, at);
CREATE INDEX versions_item ON item_versions(item_id, version);
CREATE INDEX offers_item ON offers(item_id);
CREATE INDEX decisions_status ON decisions(status);
"""
SCHEMA_VERSION = 3
CURRENCIES = ("CNY", "VND")


def home():
    custom = os.environ.get("TVTASK_HOME")
    return Path(custom).expanduser() if custom else Path.home() / ".tvtask"


def load_config(folder):
    """Read config.json from the data folder, with defaults for what is missing."""
    config = copy.deepcopy(DEFAULT_CONFIG)
    path = folder / "config.json"
    if not path.exists():
        return config
    try:
        given = json.loads(path.read_text(encoding="utf-8-sig"))
    except ValueError as error:
        raise LogError(f"{path} is not valid JSON: {error}") from error
    if not isinstance(given, dict):
        raise LogError(f"{path} must hold a JSON object")
    for key, value in given.items():
        if isinstance(config.get(key), dict) and isinstance(value, dict):
            config[key].update(value)
        else:
            config[key] = value
    return config


def new_id(prefix):
    return f"{prefix}_{secrets.token_hex(6)}"


def utc_now():
    return datetime.now(timezone.utc)


def stamp(moment):
    """UTC text with a fixed width, so that text order is time order."""
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def parse_stamp(text):
    return datetime.strptime(text, "%Y-%m-%dT%H:%M:%S.%fZ").replace(tzinfo=timezone.utc)


def read_time(field, text):
    """Accept an ISO time. Without an offset it is this computer's local time."""
    try:
        moment = datetime.fromisoformat(str(text).strip().replace("Z", "+00:00"))
    except ValueError as error:
        raise LogError(f"{field} must look like 2026-12-23T14:30; got {text!r}") from error
    moment = moment.astimezone(timezone.utc)
    if moment > utc_now() + timedelta(minutes=5):
        raise LogError(f"{field} is in the future: {text}")
    return moment


def read_date(field, text):
    try:
        return date.fromisoformat(str(text).strip()).isoformat()
    except ValueError as error:
        raise LogError(f"{field} must look like 2026-12-23; got {text!r}") from error


def read_number(field, value):
    if isinstance(value, str):
        # Refuse "1.500" and "1,500": they could mean 1500 or 1.5.
        if not re.fullmatch(r"\d+(\.\d{1,2})?", value.strip()):
            raise LogError(f"{field} must be plain digits without separators, such as 1500000; got {value!r}")
        value = float(value) if "." in value else int(value)
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 <= value < float("inf"):
        raise LogError(f"{field} must be a number that is not negative")
    return value


def read_currency(value):
    code = value.strip().upper() if isinstance(value, str) else ""
    if code not in CURRENCIES:
        raise LogError(f"currency must be one of: {', '.join(CURRENCIES)}; got {value!r}")
    return code


def add_months(moment, months):
    month = moment.month - 1 + months
    year, month = moment.year + month // 12, month % 12 + 1
    last = (date(year + month // 12, month % 12 + 1, 1) - timedelta(days=1)).day
    return moment.replace(year=year, month=month, day=min(moment.day, last))


def to_json(value):
    return json.dumps(value, ensure_ascii=False)
