"""What happened: customers, orders, items, offers, purchases and messages."""

import hashlib
import json
import re
import shutil
from pathlib import Path

from .base import (
    CURRENCIES, FINISHED, STATUSES, LogError, new_id, read_currency, read_date, read_number,
    read_time, stamp, to_json, utc_now,
)

NUMBERS = {"quantity", "target_price", "price", "min_quantity", "ship_fee", "total"}
PRICES = ("price", "target_price", "total")
DATES = {"due_date", "arrived_date"}
OBJECTS = {"specs": dict, "price_tiers": list}
ITEM_FIELDS = ("product", "quantity", "color", "size", "material", "target_price", "currency", "link", "specs", "note")

# What each kind of record needs, and what it may also have.
FIELDS = {
    "customer": (("customer_code",), ("customer_name", "group")),
    "order": (("customer_code", "title"), ("customer_name", "group", "due_date")),
    "item": (("order_id", "product"), ITEM_FIELDS[1:] + ("quote",)),
    "item_change": (("item_id",), ITEM_FIELDS + ("quote",)),
    "offer": (("item_id", "shop", "platform", "title", "price"),
              ("currency", "link", "sku", "variant", "price_tiers", "min_quantity", "ship_fee", "shop_link", "note")),
    "purchase": (("order_id", "shop", "platform", "price", "quantity"),
                 ("item_id", "currency", "site_order_no", "ship_fee", "tracking_code", "due_date", "shop_link", "note")),
    "purchase_change": (("purchase_id",),
                        ("site_order_no", "ship_fee", "tracking_code", "due_date", "arrived_date", "note")),
    "customer_message": (("direction", "summary"), ("order_id", "customer_code", "group", "quote", "at")),
    "shop_message": (("shop", "platform", "direction", "summary"), ("order_id", "quote", "at", "shop_link")),
    "status": (("order_id", "status"), ("total", "currency", "due_date", "note")),
    "receiver": (("order_id", "name", "phone", "address"), ()),
    "brief": (("order_id", "text"), ()),
    "issue": (("summary",), ("order_id",)),
    "issue_resolved": (("issue_id", "resolution"), ()),
}
CLEARABLE = {"item_change", "purchase_change"}
BRIEF_LIMIT = 2000

IMAGE_TYPES = (
    (b"\xff\xd8\xff", ".jpg"), (b"\x89PNG\r\n\x1a\n", ".png"),
    (b"GIF87a", ".gif"), (b"GIF89a", ".gif"),
)
IMAGE_LIMIT = 30 * 1024 * 1024


def clean(kind, data):
    """Check the fields of a record and return them with the right types."""
    if kind not in FIELDS:
        raise LogError(f"unknown record type {kind!r}. Use one of: {', '.join(FIELDS)}")
    required, optional = FIELDS[kind]
    unknown = set(data) - set(required) - set(optional)
    if unknown:
        raise LogError(f"unknown field for {kind}: {', '.join(sorted(unknown))}. Allowed: {', '.join(required + optional)}")
    result = {}
    for field, value in data.items():
        if value is None or value == "":
            # An empty value takes a detail away in a change, and is skipped elsewhere.
            if kind in CLEARABLE and field not in required and field not in ("product", "quote"):
                result[field] = None
            continue
        if field in NUMBERS:
            value = read_number(field, value)
        elif field in DATES:
            value = read_date(field, value)
        elif field == "currency":
            value = read_currency(value)
        elif field in OBJECTS:
            if isinstance(value, str):
                try:
                    value = json.loads(value)
                except ValueError as error:
                    raise LogError(f"{field} is not valid JSON: {error}") from error
            if not isinstance(value, OBJECTS[field]):
                raise LogError(f"{field} must be a JSON {'object' if OBJECTS[field] is dict else 'list'}")
        elif not isinstance(value, str):
            raise LogError(f"{field} must be text")
        else:
            value = value.strip()
            if not value:
                continue
        result[field] = value
    missing = [field for field in required if field not in result]
    if missing:
        raise LogError(f"{kind} needs: {', '.join(missing)}")
    if not result.get("currency") and any(result.get(field) is not None for field in PRICES):
        raise LogError(f"{kind}: a price needs its currency: {' or '.join(CURRENCIES)}")
    if result.get("direction", "in") not in ("in", "out"):
        raise LogError("direction must be 'in' (received) or 'out' (sent)")
    for tier in result.get("price_tiers") or []:
        if not isinstance(tier, dict) or set(tier) != {"min_quantity", "price"}:
            raise LogError('price_tiers must look like [{"min_quantity": 100, "price": 35}]')
        for field in tier:
            tier[field] = read_number(field, tier[field])
    return result


class Records:
    """Mixed into Store, which provides the database access."""

    # ---- writing -------------------------------------------------------

    def add(self, kind, data, source, images=()):
        """Save one record. Returns {"id", "event_id"} and, for items, "version"."""
        data = clean(kind, data)
        if not source or not source.strip():
            raise LogError("source is needed: the skill or agent that did the work")
        with self.transaction():
            result = getattr(self, f"_add_{kind}")(data, source)
            for image in images:
                self._attach(image, result, source)
        return result

    def _order(self, order_id, writable=True):
        order = self.one("SELECT * FROM orders WHERE id = ?", order_id)
        if not order:
            raise LogError(f"no order {order_id}", "not_found")
        if writable and order["trashed_at"]:
            raise LogError(f"order {order_id} is in the trash; restore it first", "trashed")
        return order

    def _item(self, item_id):
        item = self.one("SELECT * FROM items WHERE id = ?", item_id)
        if not item:
            raise LogError(f"no item {item_id}", "not_found")
        self._order(item["order_id"])
        return item

    def _touch(self, order_id):
        if order_id:
            self.run("UPDATE orders SET updated_at = ? WHERE id = ?", stamp(utc_now()), order_id)

    def _event(self, kind, source, summary, data, ref=None, order_id=None, customer_code=None):
        event_id = new_id("ev")
        if order_id and not customer_code:
            customer_code = self.one("SELECT customer_code FROM orders WHERE id = ?", order_id)["customer_code"]
        self.run(
            "INSERT INTO events (id, seq, ts, type, source, order_id, customer_code, ref, summary, data)"
            " VALUES (?, (SELECT COALESCE(MAX(seq), 0) + 1 FROM events), ?, ?, ?, ?, ?, ?, ?, ?)",
            event_id, stamp(utc_now()), kind, source, order_id, customer_code, ref, summary, to_json(data),
        )
        self._touch(order_id)
        return event_id

    def _shop(self, data):
        shop = self.one("SELECT * FROM shops WHERE platform = ? AND name = ?", data["platform"], data["shop"])
        if shop:
            if data.get("shop_link"):
                self.run("UPDATE shops SET link = ? WHERE id = ?", data["shop_link"], shop["id"])
            return shop["id"]
        shop_id = new_id("sh")
        self.run(
            "INSERT INTO shops (id, name, platform, link, created_at) VALUES (?, ?, ?, ?, ?)",
            shop_id, data["shop"], data["platform"], data.get("shop_link"), stamp(utc_now()),
        )
        return shop_id

    def _save_customer(self, data):
        code, name, group = data["customer_code"], data.get("customer_name"), data.get("group")
        self.run("INSERT OR IGNORE INTO customers (code, created_at) VALUES (?, ?)", code, stamp(utc_now()))
        if name:
            self.run("UPDATE customers SET name = ? WHERE code = ?", name, code)
        if group:
            owner = self.one("SELECT customer_code FROM customer_groups WHERE name = ?", group)
            if owner and owner["customer_code"] != code:
                raise LogError(f"group {group!r} already belongs to customer {owner['customer_code']}")
            self.run("INSERT OR IGNORE INTO customer_groups (name, customer_code) VALUES (?, ?)", group, code)

    def _add_customer(self, data, source):
        self._save_customer(data)
        code = data["customer_code"]
        event = self._event("customer", source, f"Customer {code}", data, ref=code, customer_code=code)
        return {"id": code, "event_id": event}

    def _add_order(self, data, source):
        self._save_customer(data)
        now = utc_now()
        order_id = f"DH-{now.astimezone():%Y%m%d}-{new_id('x')[2:8].upper()}"
        self.run(
            "INSERT INTO orders (id, customer_code, title, status, due_date, created_at, updated_at)"
            " VALUES (?, ?, ?, 'requested', ?, ?, ?)",
            order_id, data["customer_code"], data["title"], data.get("due_date"), stamp(now), stamp(now),
        )
        event = self._event("order", source, data["title"], data, ref=order_id, order_id=order_id)
        return {"id": order_id, "event_id": event}

    def _add_item(self, data, source):
        order_id = data.pop("order_id")
        self._order(order_id)
        count = self.one("SELECT COUNT(*) AS n FROM items WHERE order_id = ?", order_id)["n"]
        item_id = f"{order_id}-{count + 1:02d}"
        self.run("INSERT INTO items (id, order_id, created_at) VALUES (?, ?, ?)", item_id, order_id, stamp(utc_now()))
        return self._add_version(item_id, order_id, data, source, "item")

    def _add_item_change(self, data, source):
        item = self._item(data.pop("item_id"))
        current = self._fold(item["id"])
        changed = {
            field: value for field, value in data.items() if field == "quote" or current.get(field) != value
        }
        if changed.get("target_price") is not None:
            # Keep the two together, so that the price stays right if an earlier change is cancelled.
            changed["currency"] = data["currency"]
        data = changed
        if not set(data) - {"quote"}:
            raise LogError(f"nothing changes: {item['id']} already has these details")
        after = {**current, **data}
        if after.get("target_price") is not None and not after.get("currency"):
            raise LogError("the target price still needs its currency")
        return self._add_version(item["id"], item["order_id"], data, source, "item_change")

    def _add_version(self, item_id, order_id, data, source, kind):
        quote = data.pop("quote", None)
        version = self.one(
            "SELECT COALESCE(MAX(version), 0) + 1 AS n FROM item_versions WHERE item_id = ?", item_id)["n"]
        version_id = new_id("iv")
        self.run(
            "INSERT INTO item_versions (id, item_id, version, changes, quote, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            version_id, item_id, version, to_json(data), quote, stamp(utc_now()),
        )
        summary = data["product"] if kind == "item" else ", ".join(
            f"{field}: {'removed' if value is None else to_json(value) if isinstance(value, dict) else value}"
            for field, value in data.items())
        event = self._event(kind, source, summary, {"item_id": item_id, "version": version, **data},
                            ref=version_id, order_id=order_id)
        return {"id": item_id, "version": version, "event_id": event}

    def _add_offer(self, data, source):
        item = self._item(data["item_id"])
        offer_id = new_id("of")
        self.run(
            "INSERT INTO offers (id, item_id, shop_id, title, link, sku, variant, price, currency, price_tiers,"
            " min_quantity, ship_fee, note, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            offer_id, item["id"], self._shop(data), data["title"], data.get("link"), data.get("sku"),
            data.get("variant"), data["price"], data["currency"],
            to_json(data["price_tiers"]) if data.get("price_tiers") else None,
            data.get("min_quantity"), data.get("ship_fee"), data.get("note"), stamp(utc_now()),
        )
        summary = f"{data['shop']}: {data['title']}, {data['price']} {data['currency']}"
        event = self._event("offer", source, summary, data, ref=offer_id, order_id=item["order_id"])
        return {"id": offer_id, "event_id": event}

    def _add_purchase(self, data, source):
        self._order(data["order_id"])
        if data.get("item_id") and self._item(data["item_id"])["order_id"] != data["order_id"]:
            raise LogError(f"item {data['item_id']} is not in order {data['order_id']}")
        purchase_id = new_id("pu")
        self.run(
            "INSERT INTO purchases (id, order_id, item_id, shop_id, site_order_no, price, quantity, currency,"
            " ship_fee, tracking_code, due_date, note, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            purchase_id, data["order_id"], data.get("item_id"), self._shop(data), data.get("site_order_no"),
            data["price"], data["quantity"], data["currency"], data.get("ship_fee"),
            data.get("tracking_code"), data.get("due_date"), data.get("note"), stamp(utc_now()),
        )
        summary = f"{data['shop']}: {data['quantity']} x {data['price']} {data['currency']}"
        event = self._event("purchase", source, summary, data, ref=purchase_id, order_id=data["order_id"])
        return {"id": purchase_id, "event_id": event}

    def _add_purchase_change(self, data, source):
        purchase_id = data.pop("purchase_id")
        purchase = self.one("SELECT * FROM purchases WHERE id = ? AND voided = 0", purchase_id)
        if not purchase or not purchase["order_id"]:
            raise LogError(f"no purchase {purchase_id}", "not_found")
        self._order(purchase["order_id"])
        if not data:
            raise LogError("purchase_change needs at least one detail to change")
        summary = ", ".join(f"{field}: {'removed' if value is None else value}" for field, value in data.items())
        event = self._event("purchase_change", source, summary, data, ref=purchase_id, order_id=purchase["order_id"])
        self._apply_purchase(purchase_id)
        return {"id": purchase_id, "event_id": event}

    def _apply_purchase(self, purchase_id):
        """Work out the changeable details from the events that still count."""
        now = dict.fromkeys(FIELDS["purchase_change"][1])
        for row in self.all(
                "SELECT data FROM events WHERE ref = ? AND type IN ('purchase', 'purchase_change') AND voided = 0"
                " ORDER BY seq", purchase_id):
            data = json.loads(row["data"])
            now.update({field: data[field] for field in now if field in data})
        self.run(f"UPDATE purchases SET {', '.join(f'{field} = ?' for field in now)} WHERE id = ?",
                 *now.values(), purchase_id)

    def _message(self, party, data, source, customer_code=None, shop_id=None):
        order_id = data.get("order_id")
        message_id = new_id("ms")
        at = read_time("at", data["at"]) if data.get("at") else utc_now()
        self.run(
            "INSERT INTO messages (id, party, direction, order_id, customer_code, shop_id, group_name, summary,"
            " quote, at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            message_id, party, data["direction"], order_id, customer_code, shop_id, data.get("group"),
            data["summary"], data.get("quote"), stamp(at),
        )
        event = self._event(f"{party}_message", source, data["summary"], data, ref=message_id,
                            order_id=order_id, customer_code=customer_code)
        return {"id": message_id, "event_id": event}

    def _add_customer_message(self, data, source):
        code = data.get("customer_code")
        if data.get("order_id"):
            owner = self._order(data["order_id"])["customer_code"]
            if code and code != owner:
                raise LogError(f"order {data['order_id']} belongs to customer {owner}, not {code}")
            code = owner
        if not code:
            raise LogError("customer_message needs order_id or customer_code")
        self._save_customer({"customer_code": code, "group": data.get("group")})
        return self._message("customer", data, source, customer_code=code)

    def _add_shop_message(self, data, source):
        if data.get("order_id"):
            self._order(data["order_id"])
        return self._message("shop", data, source, shop_id=self._shop(data))

    def _add_status(self, data, source):
        order = self._order(data["order_id"])
        if data["status"] not in STATUSES:
            raise LogError(f"status must be one of: {', '.join(STATUSES)}")
        event = self._event("status", source, data.get("note") or data["status"], data,
                            ref=order["id"], order_id=order["id"])
        self._apply_status(order["id"])
        return {"id": order["id"], "event_id": event}

    def _apply_status(self, order_id):
        """Work out status, total and due date from the events that still count."""
        order = self._order(order_id)
        rows = self.all(
            "SELECT ts, type, data FROM events WHERE order_id = ? AND type IN ('order', 'status') AND voided = 0"
            " ORDER BY seq", order_id)
        now = {"status": "requested", "total": None, "currency": None, "due_date": None}
        finished_at = None
        for row in rows:
            data = json.loads(row["data"])
            now.update({field: data[field] for field in now if field in data})
            if now["status"] not in FINISHED:
                finished_at = None
            elif finished_at is None:
                finished_at = row["ts"]
        keep_from = order["keep_from"] if order["finished_at"] == finished_at else finished_at
        self.run(
            "UPDATE orders SET status = ?, total = ?, currency = ?, due_date = ?, finished_at = ?, keep_from = ?"
            " WHERE id = ?", now["status"], now["total"], now["currency"], now["due_date"], finished_at, keep_from,
            order_id)
        if finished_at:
            self.run("UPDATE decisions SET status = 'expired', revision = revision + 1"
                     " WHERE order_id = ? AND status IN ('waiting', 'approved')", order_id)

    def _add_receiver(self, data, source):
        order = self._order(data["order_id"])
        if order["status"] in ("requested", "sourcing", "quoted"):
            raise LogError("save the receiver only after the customer has confirmed the order")
        self.run("UPDATE orders SET receiver_name = ?, receiver_phone = ?, receiver_address = ? WHERE id = ?",
                 data["name"], data["phone"], data["address"], order["id"])
        # The details stay out of the history, which is shown and exported more widely.
        event = self._event("receiver", source, "Receiver details saved", {}, ref=order["id"], order_id=order["id"])
        return {"id": order["id"], "event_id": event}

    def _add_brief(self, data, source):
        order = self._order(data["order_id"])
        if len(data["text"]) > BRIEF_LIMIT:
            raise LogError(f"the brief must be at most {BRIEF_LIMIT} characters; it has {len(data['text'])}")
        self.run("UPDATE orders SET brief = ? WHERE id = ?", data["text"], order["id"])
        event = self._event("brief", source, "Brief updated", {}, ref=order["id"], order_id=order["id"])
        return {"id": order["id"], "event_id": event}

    def _add_issue(self, data, source):
        if data.get("order_id"):
            self._order(data["order_id"])
        issue_id = new_id("is")
        self.run("INSERT INTO issues (id, order_id, summary, created_at) VALUES (?, ?, ?, ?)",
                 issue_id, data.get("order_id"), data["summary"], stamp(utc_now()))
        event = self._event("issue", source, data["summary"], data, ref=issue_id, order_id=data.get("order_id"))
        return {"id": issue_id, "event_id": event}

    def _add_issue_resolved(self, data, source):
        issue = self.one("SELECT * FROM issues WHERE id = ? AND voided = 0", data["issue_id"])
        if not issue:
            raise LogError(f"no issue {data['issue_id']}", "not_found")
        if issue["resolved_at"]:
            raise LogError(f"issue {issue['id']} is already resolved")
        self.run("UPDATE issues SET resolved_at = ?, resolution = ? WHERE id = ?",
                 stamp(utc_now()), data["resolution"], issue["id"])
        event = self._event("issue_resolved", source, data["resolution"], data, ref=issue["id"],
                            order_id=issue["order_id"])
        return {"id": issue["id"], "event_id": event}

    # ---- images --------------------------------------------------------

    def _attach(self, path, result, source):
        path = Path(path).expanduser()
        if not path.is_file():
            raise LogError(f"no image file {path}")
        if path.stat().st_size > IMAGE_LIMIT:
            raise LogError(f"{path.name} is larger than 30 MB")
        with open(path, "rb") as handle:
            head = handle.read(16)
        suffix = next((ext for magic, ext in IMAGE_TYPES if head.startswith(magic)), None)
        if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
            suffix = ".webp"
        if not suffix:
            raise LogError(f"{path.name} is not a JPEG, PNG, GIF or WebP image")
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        self.images.mkdir(parents=True, exist_ok=True)
        target = self.images / (digest + suffix)
        if not target.exists():
            partial = target.with_name(f"{target.name}.{new_id('tmp')}")
            shutil.copyfile(path, partial)
            partial.replace(target)
        self.run("INSERT OR IGNORE INTO images (hash, file, created_at) VALUES (?, ?, ?)",
                 digest, target.name, stamp(utc_now()))
        order = self.one("SELECT order_id FROM events WHERE id = ?", result["event_id"])["order_id"]
        self.run(
            "INSERT OR IGNORE INTO image_links (hash, owner_id, order_id, event_id) VALUES (?, ?, ?, ?)",
            digest, result["id"], order, result["event_id"])

    def image_path(self, name):
        """The file of a stored image. Names come from the reads below, never from a path."""
        if not self.one("SELECT 1 FROM images WHERE file = ?", name):
            raise LogError(f"no image {name}", "not_found")
        return self.images / name

    def _images(self, owner_id):
        rows = self.all(
            "SELECT i.file FROM images i WHERE i.hash IN"
            " (SELECT hash FROM image_links WHERE owner_id = ? AND voided = 0) ORDER BY i.created_at, i.file", owner_id)
        return [row["file"] for row in rows]

    # ---- correcting ----------------------------------------------------

    def void(self, event_id, source, reason):
        """Mark a wrong record as cancelled. It stays in the order's history."""
        if not reason or not reason.strip():
            raise LogError("say why the record is wrong")
        with self.transaction():
            event = self.one("SELECT * FROM events WHERE id = ?", event_id)
            if not event:
                raise LogError(f"no event {event_id}", "not_found")
            if event["voided"]:
                raise LogError(f"event {event_id} is already cancelled")
            if event["order_id"]:
                self._order(event["order_id"])
            tables = {
                "item": "item_versions", "item_change": "item_versions", "offer": "offers", "purchase": "purchases",
                "customer_message": "messages", "shop_message": "messages", "issue": "issues",
            }
            if event["type"] not in (*tables, "status", "purchase_change"):
                raise LogError(f"a {event['type']} record cannot be cancelled; add a new record that corrects it")
            if event["type"] == "item" and self.one(
                    "SELECT 1 FROM item_versions v JOIN item_versions first ON first.item_id = v.item_id"
                    " WHERE first.id = ? AND v.id != first.id AND v.voided = 0", event["ref"]):
                raise LogError("cancel the later changes of this item first")
            self.run("UPDATE events SET voided = 1 WHERE id = ?", event_id)
            self.run("UPDATE image_links SET voided = 1 WHERE event_id = ?", event_id)
            if event["type"] == "status":
                self._apply_status(event["order_id"])
            elif event["type"] == "purchase_change":
                self._apply_purchase(event["ref"])
            else:
                self.run(f"UPDATE {tables[event['type']]} SET voided = 1 WHERE id = ?", event["ref"])
            return self._event("void", source, reason.strip(), {"event_id": event_id}, ref=event_id,
                               order_id=event["order_id"], customer_code=event["customer_code"])

    # ---- reading -------------------------------------------------------

    def _fold(self, item_id):
        """The item's details now, after every change that still counts."""
        details = {}
        for row in self.all(
                "SELECT changes FROM item_versions WHERE item_id = ? AND voided = 0 ORDER BY version", item_id):
            details.update(json.loads(row["changes"]))
        return {field: value for field, value in details.items() if value is not None}

    def item(self, item_id):
        row = self.one("SELECT * FROM items WHERE id = ?", item_id)
        if not row:
            raise LogError(f"no item {item_id}", "not_found")
        versions = self.all(
            "SELECT v.version, v.changes, v.quote, v.created_at, v.voided, e.id AS event_id, e.source"
            " FROM item_versions v JOIN events e ON e.ref = v.id WHERE v.item_id = ? ORDER BY v.version", item_id)
        for version in versions:
            version["changes"], version["voided"] = json.loads(version["changes"]), bool(version["voided"])
            version["images"] = [row["file"] for row in self.all(
                "SELECT i.file FROM image_links l JOIN images i USING (hash) WHERE l.event_id = ? ORDER BY i.file",
                version["event_id"])]
        offers = self.all(
            "SELECT o.*, s.name AS shop, s.platform FROM offers o JOIN shops s ON s.id = o.shop_id"
            " WHERE o.item_id = ? AND o.voided = 0 ORDER BY o.created_at", item_id)
        return {
            "id": item_id, "order_id": row["order_id"], **self._fold(item_id), "images": self._images(item_id),
            "versions": versions,
            "offers": [{**offer, "price_tiers": json.loads(offer["price_tiers"] or "[]"),
                        "images": self._images(offer["id"])} for offer in offers],
        }

    def receiver(self, order_id):
        """The receiver's full details, or None. Show them only when asked."""
        order = self._order(order_id, writable=False)
        details = {field: order[f"receiver_{field}"] for field in ("name", "phone", "address")}
        return details if details["phone"] else None

    def order(self, order_id):
        """Everything about one order, with the receiver's details masked."""
        order = self._order(order_id, writable=False)
        details = {field: order.pop(f"receiver_{field}") for field in ("name", "phone", "address")}
        order["receiver"] = details["phone"] and {
            "name": details["name"], "phone": "*" * (len(details["phone"]) - 3) + details["phone"][-3:],
            "address": "***",
        }
        order["customer_name"] = self.one("SELECT name FROM customers WHERE code = ?", order["customer_code"])["name"]
        order["groups"] = [row["name"] for row in self.all(
            "SELECT name FROM customer_groups WHERE customer_code = ? ORDER BY name", order["customer_code"])]
        order["items"] = [self.item(row["id"]) for row in self.all(
            "SELECT id FROM items i WHERE order_id = ? AND EXISTS"
            " (SELECT 1 FROM item_versions v WHERE v.item_id = i.id AND v.voided = 0) ORDER BY id", order_id)]
        order["purchases"] = self.all(
            "SELECT p.*, s.name AS shop, s.platform FROM purchases p JOIN shops s ON s.id = p.shop_id"
            " WHERE p.order_id = ? AND p.voided = 0 ORDER BY p.created_at", order_id)
        order["statuses"] = [
            {"at": row["ts"], "event_id": row["id"], "source": row["source"], **json.loads(row["data"])}
            for row in self.all("SELECT id, ts, source, data FROM events WHERE order_id = ? AND type = 'status'"
                                " AND voided = 0 ORDER BY seq", order_id)]
        order["messages"] = self.messages(order_id=order_id)
        order["issues"] = self.issues(order_id=order_id, include_resolved=True)
        order["decisions"] = self.decisions(order_id=order_id)
        return order

    def orders(self, open_only=False, customer_code=None, trashed=False):
        """Orders with their customer and item count, most recently updated first."""
        rows = self.all(
            "SELECT o.id, o.customer_code, c.name AS customer_name, o.title, o.status, o.total, o.currency,"
            " o.due_date, o.created_at, o.updated_at, o.finished_at, o.trashed_at,"
            " (SELECT COUNT(DISTINCT i.id) FROM items i JOIN item_versions v ON v.item_id = i.id AND v.voided = 0"
            "  WHERE i.order_id = o.id) AS item_count"
            " FROM orders o JOIN customers c ON c.code = o.customer_code"
            " WHERE (o.trashed_at IS NOT NULL) = ? AND (? IS NULL OR o.customer_code = ?)"
            " AND (? = 0 OR o.finished_at IS NULL) ORDER BY o.updated_at DESC",
            int(trashed), customer_code, customer_code, int(open_only))
        return rows

    def customers(self):
        rows = self.all(
            "SELECT c.code, c.name, COUNT(o.id) AS open_orders,"
            " (SELECT MAX(at) FROM messages m WHERE m.customer_code = c.code AND m.voided = 0) AS last_message_at"
            " FROM customers c LEFT JOIN orders o ON o.customer_code = c.code AND o.finished_at IS NULL"
            " AND o.trashed_at IS NULL GROUP BY c.code ORDER BY last_message_at DESC, c.code")
        for row in rows:
            row["groups"] = [group["name"] for group in self.all(
                "SELECT name FROM customer_groups WHERE customer_code = ? ORDER BY name", row["code"])]
        return rows

    def find_customer(self, group):
        """Which customer a Zalo group belongs to, or None."""
        known = self.one("SELECT customer_code FROM customer_groups WHERE name = ?", group)
        if known:
            return known["customer_code"]
        try:
            match = re.search(self.config["customer_group_pattern"], group)
            return match.group(1) if match else None
        except (re.error, IndexError, TypeError) as error:
            raise LogError(f"customer_group_pattern in config.json is not valid: {error}") from error

    def messages(self, order_id=None, limit=None):
        rows = self.all(
            "SELECT m.id, m.party, m.direction, m.order_id, m.customer_code, m.group_name, m.summary, m.quote, m.at,"
            " s.name AS shop, s.platform FROM messages m LEFT JOIN shops s ON s.id = m.shop_id"
            " LEFT JOIN orders o ON o.id = m.order_id"
            " WHERE m.voided = 0 AND m.summary != '' AND o.trashed_at IS NULL AND (? IS NULL OR m.order_id = ?)"
            " ORDER BY m.at DESC LIMIT ?", order_id, order_id, -1 if limit is None else limit)
        for row in rows:
            row["images"] = self._images(row["id"])
        return rows[::-1]

    def issues(self, order_id=None, include_resolved=False):
        return self.all(
            "SELECT i.id, i.order_id, i.summary, i.created_at, i.resolved_at, i.resolution FROM issues i"
            " LEFT JOIN orders o ON o.id = i.order_id"
            " WHERE i.voided = 0 AND o.trashed_at IS NULL AND (? IS NULL OR i.order_id = ?)"
            " AND (? OR i.resolved_at IS NULL) ORDER BY i.created_at", order_id, order_id, int(include_resolved))

    def history(self, order_id=None, customer_code=None, kind=None, text=None, since=None, until=None,
                limit=200, before=None):
        """Events, newest first. Pass the last `seq` as `before` for the next page."""
        rows = self.all(
            "SELECT e.* FROM events e LEFT JOIN orders o ON o.id = e.order_id"
            " WHERE o.trashed_at IS NULL AND (:order_id IS NULL OR e.order_id = :order_id)"
            " AND (:customer IS NULL OR e.customer_code = :customer) AND (:kind IS NULL OR e.type = :kind)"
            " AND (:text IS NULL OR instr(casefold(e.summary || ' ' || e.data), casefold(:text)))"
            " AND (:since IS NULL OR e.ts >= :since) AND (:until IS NULL OR e.ts < :until)"
            " AND (:before IS NULL OR e.seq < :before) ORDER BY e.seq DESC LIMIT :limit",
            order_id=order_id, customer=customer_code, kind=kind, text=text, before=before, limit=limit,
            since=stamp(since) if since else None, until=stamp(until) if until else None)
        for row in rows:
            row["data"], row["voided"] = json.loads(row["data"]), bool(row["voided"])
        return rows

    def context(self, order_id):
        """The short version an agent reads before working on an order."""
        order = self.order(order_id)
        for item in order["items"]:
            item["version_count"] = len(item.pop("versions"))
        messages, order["messages"] = order["messages"], []
        order["messages"] = messages[-6:]
        order["message_count"] = len(messages)
        order["issues"] = [issue for issue in order["issues"] if not issue["resolved_at"]]
        order["decisions"] = [row for row in order["decisions"] if row["status"] in ("waiting", "approved", "running")]
        return order

    def reorder(self, item_id, source, customer_code=None):
        """Start a new order from an item bought before, with the same details."""
        old = self.item(item_id)
        details = {field: old[field] for field in ITEM_FIELDS if field in old}
        if not details:
            raise LogError(f"item {item_id} was cancelled")
        with self.transaction():
            code = customer_code or self._order(old["order_id"])["customer_code"]
            order = self._add_order(clean("order", {"customer_code": code, "title": details["product"]}), source)
            details["order_id"] = order["id"]
            item = self._add_item(details, source)
            for row in self.all("SELECT DISTINCT hash FROM image_links WHERE owner_id = ? AND voided = 0", item_id):
                self.run("INSERT INTO image_links (hash, owner_id, order_id, event_id) VALUES (?, ?, ?, ?)",
                         row["hash"], item["id"], order["id"], item["event_id"])
            self._event("reorder", source, f"Same as {item_id}", {"item_id": item_id}, ref=item_id,
                        order_id=order["id"])
        return {"order_id": order["id"], "item_id": item["id"], "previous_offers": old["offers"]}

    def find_items(self, text):
        """Items ordered before whose details contain the text, newest first."""
        found = []
        for row in self.all("SELECT i.id, i.order_id, i.created_at FROM items i JOIN orders o ON o.id = i.order_id"
                            " WHERE o.trashed_at IS NULL ORDER BY i.created_at DESC"):
            details = self._fold(row["id"])
            if details and text.casefold() in to_json(details).casefold():
                found.append({**row, **details, "images": self._images(row["id"])})
        return found
