"""Keeping, trashing and deleting. Only finished orders ever leave the log.

A finished order is kept for KEEP_MONTHS, moves to the trash by itself, and may
be deleted for good after TRASH_DAYS there, once the user confirms.
"""

import sqlite3
from datetime import datetime, timedelta

from .base import KEEP_MONTHS, TRASH_DAYS, LogError, add_months, parse_stamp, stamp, utc_now
from .decisions import USER

BACKUPS_KEPT = 7


class Retention:
    """Mixed into Store."""

    def _daily_upkeep(self):
        """Once a day: move old finished orders to the trash and back up."""
        today = datetime.now().date().isoformat()
        if self.get_state("upkeep") == today:
            return
        with self.transaction():
            if self.get_state("upkeep") == today:
                return
            self.set_state("upkeep", today)
            self._sweep()
        self._backup()

    def _sweep(self):
        now = utc_now()
        for order in self.all("SELECT id, keep_from FROM orders WHERE finished_at IS NOT NULL AND trashed_at IS NULL"):
            if add_months(parse_stamp(order["keep_from"]), KEEP_MONTHS) <= now:
                self._event("trashed", "data-log", f"Kept for {KEEP_MONTHS} months", {}, ref=order["id"],
                            order_id=order["id"])
                self.run("UPDATE orders SET trashed_at = ? WHERE id = ?", stamp(now), order["id"])

    def trash(self):
        """Orders in the trash, with the time each may be deleted for good."""
        rows = self.orders(trashed=True)
        for row in rows:
            deletable = parse_stamp(row["trashed_at"]) + timedelta(days=TRASH_DAYS)
            row["deletable_at"], row["deletable"] = stamp(deletable), deletable <= utc_now()
        return rows

    def restore(self, order_id):
        """Take an order out of the trash. It is then kept for another full period."""
        with self.transaction():
            if not self._order(order_id, writable=False)["trashed_at"]:
                raise LogError(f"order {order_id} is not in the trash")
            self.run("UPDATE orders SET trashed_at = NULL, keep_from = ? WHERE id = ?", stamp(utc_now()), order_id)
            self._event("restored", USER, "Restored from the trash", {}, ref=order_id, order_id=order_id)

    def purge(self, order_id, confirm):
        """Delete an order for good, from the dashboard. `confirm` must repeat the order id."""
        if confirm != order_id:
            raise LogError("confirm by repeating the order id")
        with self.transaction():
            order = self._order(order_id, writable=False)
            if not order["trashed_at"]:
                raise LogError(f"order {order_id} is not in the trash", "too_early")
            if parse_stamp(order["trashed_at"]) + timedelta(days=TRASH_DAYS) > utc_now():
                raise LogError(f"order {order_id} must stay in the trash for {TRASH_DAYS} days", "too_early")
            # Shops keep their prices and timing; everything about the customer goes.
            self.run("DELETE FROM messages WHERE order_id = ? AND party = 'customer'", order_id)
            self.run("UPDATE messages SET summary = '', quote = NULL, group_name = NULL WHERE order_id = ?", order_id)
            self.run("UPDATE offers SET note = NULL WHERE item_id IN (SELECT id FROM items WHERE order_id = ?)",
                     order_id)
            self.run("UPDATE purchases SET note = NULL, site_order_no = NULL, tracking_code = NULL WHERE order_id = ?",
                     order_id)
            self.run("DELETE FROM image_links WHERE order_id = ?", order_id)
            self.run("DELETE FROM orders WHERE id = ?", order_id)
            # A boss's message goes once none of its tasks are left; by now it is too old to be followed again.
            self.run("DELETE FROM admin_messages WHERE id NOT IN"
                     " (SELECT message_id FROM decisions WHERE message_id IS NOT NULL)")
            self.run("INSERT INTO purged (order_id, purged_at, purged_by) VALUES (?, ?, ?)",
                     order_id, stamp(utc_now()), USER)
        self._forget_deleted()

    def delete_customer(self, code):
        """Delete a customer who has no orders left, from the dashboard."""
        with self.transaction():
            if not self.one("SELECT 1 FROM customers WHERE code = ?", code):
                raise LogError(f"no customer {code}", "not_found")
            if self.one("SELECT 1 FROM orders WHERE customer_code = ?", code):
                raise LogError(f"customer {code} still has orders", "too_early")
            self.run("DELETE FROM image_links WHERE event_id IN (SELECT id FROM events WHERE customer_code = ?)", code)
            self.run("DELETE FROM events WHERE customer_code = ?", code)
            self.run("DELETE FROM customers WHERE code = ?", code)
        self._forget_deleted()

    def _forget_deleted(self):
        """Remove deleted data from the image folder, the free space and the backups."""
        with self.transaction():
            unused = self.all("SELECT hash, file FROM images WHERE hash NOT IN (SELECT hash FROM image_links)")
            for image in unused:
                self.run("DELETE FROM images WHERE hash = ?", image["hash"])
                (self.images / image["file"]).unlink(missing_ok=True)
        self.db.execute("VACUUM")
        self.db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        for path in self.backups.glob("*.db"):
            path.unlink()
        self._backup()

    def _backup(self):
        self.backups.mkdir(exist_ok=True)
        target = self.backups / f"tvtask-{datetime.now():%Y%m%d}.db"
        partial = target.with_suffix(".partial")
        copy = sqlite3.connect(partial)
        try:
            self.db.backup(copy)
        finally:
            copy.close()
        partial.replace(target)
        for old in sorted(self.backups.glob("*.db"))[:-BACKUPS_KEPT]:
            old.unlink()
