"""Reminders, shop profiles and the daily report, all worked out from the log."""

import csv
import json
from datetime import datetime, time, timedelta

from .base import FINISHED, LogError, parse_stamp, read_number, stamp, utc_now


def _day(day):
    """Start and end of a local calendar day."""
    start = datetime.combine(day, time()).astimezone()
    end = datetime.combine(day + timedelta(days=1), time()).astimezone()
    return stamp(start), stamp(end)


def _csv_cell(value):
    # Text from chats can start with "=", which a spreadsheet would run as a formula.
    if isinstance(value, str) and value.lstrip()[:1] in ("=", "+", "-", "@"):
        return "'" + value
    return value


class Reports:
    """Mixed into Store."""

    def reminders(self):
        """What is waiting too long, longest wait first."""
        now, today = utc_now(), datetime.now().date().isoformat()
        found = []
        limits = self.config["reminders"]
        for party in ("customer", "shop"):
            hours = read_number(f"{party}_waiting_hours", limits[f"{party}_waiting_hours"])
            # A customer waits when their message is the last one; a shop owes an answer when ours is.
            rows = self.all(
                "SELECT m.order_id, m.customer_code, m.summary, m.at, m.direction, s.name AS shop, s.platform,"
                " ROW_NUMBER() OVER (PARTITION BY m.order_id, m.customer_code, m.shop_id"
                "  ORDER BY m.at DESC, m.rowid DESC) AS place"
                " FROM messages m LEFT JOIN orders o ON o.id = m.order_id LEFT JOIN shops s ON s.id = m.shop_id"
                " WHERE m.party = ? AND m.voided = 0 AND m.summary != '' AND o.finished_at IS NULL"
                " AND o.trashed_at IS NULL", party)
            for row in rows:
                late = now - parse_stamp(row["at"]) > timedelta(hours=hours)
                if row["place"] == 1 and row["direction"] == ("in" if party == "customer" else "out") and late:
                    found.append({
                        "kind": f"{party}_waiting", "order_id": row["order_id"],
                        "customer_code": row["customer_code"], "shop": row["shop"], "platform": row["platform"],
                        "since": row["at"], "summary": row["summary"]})
        for row in self.all(
                "SELECT p.order_id, o.customer_code, p.due_date, s.name AS shop, s.platform, p.tracking_code"
                " FROM purchases p JOIN orders o ON o.id = p.order_id JOIN shops s ON s.id = p.shop_id"
                " WHERE p.voided = 0 AND p.arrived_date IS NULL AND p.due_date < ? AND o.finished_at IS NULL"
                " AND o.trashed_at IS NULL", today):
            found.append({"kind": "delivery_late", "since": row.pop("due_date"),
                          "summary": row.pop("tracking_code"), **row})
        for row in self.all(
                "SELECT id AS order_id, customer_code, due_date AS since, title AS summary FROM orders"
                " WHERE due_date < ? AND finished_at IS NULL AND trashed_at IS NULL", today):
            found.append({"kind": "order_late", "shop": None, "platform": None, **row})
        return sorted(found, key=lambda row: row["since"])

    def shops(self):
        """Every shop with how it has performed so far."""
        shops = self.all("SELECT * FROM shops ORDER BY name")
        for shop in shops:
            waits, asked = [], {}
            for row in self.all("SELECT order_id, direction, at FROM messages WHERE shop_id = ? AND voided = 0"
                                " ORDER BY at, rowid", shop["id"]):
                if row["direction"] == "out":
                    asked.setdefault(row["order_id"], row["at"])
                elif row["order_id"] in asked:
                    waits.append((parse_stamp(row["at"]) - parse_stamp(asked.pop(row["order_id"]))).total_seconds())
            shop["reply_hours"] = round(sum(waits) / len(waits) / 3600, 1) if waits else None
            shop.update(self.one(
                "SELECT COUNT(*) AS purchases, COALESCE(SUM(arrived_date > due_date"
                " OR (arrived_date IS NULL AND due_date < ?)), 0) AS late"
                " FROM purchases WHERE shop_id = ? AND voided = 0", datetime.now().date().isoformat(), shop["id"]))
        return shops

    def shop(self, shop_id):
        """One shop's profile, with its offers and purchases, newest first."""
        profile = next((shop for shop in self.shops() if shop["id"] == shop_id), None)
        if not profile:
            raise LogError(f"no shop {shop_id}", "not_found")
        offers = self.all("SELECT * FROM offers WHERE shop_id = ? AND voided = 0 ORDER BY created_at DESC", shop_id)
        profile["offers"] = [{**offer, "price_tiers": json.loads(offer["price_tiers"] or "[]")} for offer in offers]
        profile["bought"] = self.all(
            "SELECT * FROM purchases WHERE shop_id = ? AND voided = 0 ORDER BY created_at DESC", shop_id)
        return profile

    def daily(self, day):
        """The report for one local day: what was done, what waits, what needs the user."""
        start, end = _day(day)
        done = self.all(
            "SELECT e.ts, e.type, e.order_id, e.customer_code, e.summary, e.data FROM events e"
            " LEFT JOIN orders o ON o.id = e.order_id WHERE e.ts >= ? AND e.ts < ? AND e.voided = 0"
            " AND o.trashed_at IS NULL AND e.type IN"
            " ('order', 'status', 'purchase', 'decision_answer', 'decision_result', 'admin_order') ORDER BY e.seq",
            start, end)
        for row in done:
            row["data"] = json.loads(row["data"])
        counts = {row["type"]: row["n"] for row in self.all(
            "SELECT e.type, COUNT(*) AS n FROM events e LEFT JOIN orders o ON o.id = e.order_id"
            " WHERE e.ts >= ? AND e.ts < ? AND e.voided = 0 AND o.trashed_at IS NULL GROUP BY e.type", start, end)}
        # The orders still open when the day ended, with their status at that time.
        open_orders = []
        for order in self.all(
                "SELECT o.id, o.title, o.customer_code, c.name AS customer_name FROM orders o"
                " JOIN customers c ON c.code = o.customer_code WHERE o.created_at < ? AND o.trashed_at IS NULL"
                " ORDER BY o.created_at", end):
            last = self.one(
                "SELECT data FROM events WHERE order_id = ? AND type = 'status' AND voided = 0 AND ts < ?"
                " ORDER BY seq DESC LIMIT 1", order["id"], end)
            order["status"] = json.loads(last["data"])["status"] if last else "requested"
            if order["status"] not in FINISHED:
                open_orders.append(order)
        waiting = [
            row for row in self.decisions()
            if row["created_at"] < end and not (row["answered_at"] and row["answered_at"] < end)
            and row["status"] not in ("expired", "replaced")]
        issues = [
            row for row in self.issues(include_resolved=True)
            if row["created_at"] < end and not (row["resolved_at"] and row["resolved_at"] < end)]
        return {"day": day.isoformat(), "counts": counts, "done": done, "open_orders": open_orders,
                "decisions": waiting, "issues": issues}

    def export_csv(self, folder):
        """Write one spreadsheet file per kind of record. Returns the paths."""
        folder.mkdir(parents=True, exist_ok=True)
        not_trashed = " WHERE o.trashed_at IS NULL"
        tables = {
            "orders": self.orders(),
            "items": [
                {"id": item["id"], "order_id": item["order_id"], **self._fold(item["id"])}
                for item in self.all("SELECT i.* FROM items i JOIN orders o ON o.id = i.order_id" + not_trashed)
                if self._fold(item["id"])],
            "offers": self.all(
                "SELECT i.order_id, f.*, s.name AS shop, s.platform FROM offers f JOIN shops s ON s.id = f.shop_id"
                " LEFT JOIN items i ON i.id = f.item_id LEFT JOIN orders o ON o.id = i.order_id"
                + not_trashed + " AND f.voided = 0"),
            "purchases": self.all(
                "SELECT p.*, s.name AS shop, s.platform FROM purchases p JOIN shops s ON s.id = p.shop_id"
                " LEFT JOIN orders o ON o.id = p.order_id" + not_trashed + " AND p.voided = 0"),
            "messages": self.messages(),
        }
        paths = []
        for name, rows in tables.items():
            columns = list(dict.fromkeys(key for row in rows for key in row if key not in ("images", "voided")))
            path = folder / f"{name}.csv"
            # The BOM makes Excel read Vietnamese text correctly.
            with open(path, "w", encoding="utf-8-sig", newline="") as handle:
                writer = csv.DictWriter(handle, columns, extrasaction="ignore")
                writer.writeheader()
                for row in rows:
                    writer.writerow({
                        key: _csv_cell(json.dumps(value, ensure_ascii=False) if isinstance(value, (dict, list)) else value)
                        for key, value in row.items()})
            paths.append(path)
        return paths
