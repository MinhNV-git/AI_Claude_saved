"""The database connection and the class that every caller uses."""

import json
import os
import sqlite3
from contextlib import contextmanager

from .base import SCHEMA, SCHEMA_VERSION, LogError, home, load_config, new_id, read_number
from .decisions import Decisions
from .records import Records
from .reports import Reports
from .retention import Retention


class Store(Records, Decisions, Reports, Retention):
    """One connection to the data folder. Open one per thread or web request:

        with Store() as store:
            store.orders()
    """

    def __init__(self, folder=None):
        self.folder = folder or home()
        self.images = self.folder / "images"
        self.backups = self.folder / "backups"
        self.folder.mkdir(parents=True, exist_ok=True)
        if os.name != "nt":
            os.chmod(self.folder, 0o700)
        self.config = load_config(self.folder)
        # Transactions are opened by hand, in transaction().
        self.db = sqlite3.connect(self.folder / "tvtask.db", timeout=15, isolation_level=None)
        self.db.row_factory = lambda cursor, row: {
            column[0]: value for column, value in zip(cursor.description, row)}
        self.db.create_function("casefold", 1, lambda text: text.casefold() if text else text, deterministic=True)
        try:
            self.db.execute("PRAGMA journal_mode = WAL")
            self.db.execute("PRAGMA foreign_keys = ON")
            self.db.execute("PRAGMA secure_delete = ON")
            self._prepare()
            self._daily_upkeep()
        except BaseException:
            self.db.close()
            raise

    def _prepare(self):
        if self.one("PRAGMA user_version")["user_version"] == SCHEMA_VERSION:
            return
        with self.transaction():
            version = self.one("PRAGMA user_version")["user_version"]
            if version == 0:
                for statement in SCHEMA.split(";"):
                    if statement.strip():
                        self.db.execute(statement)
                self.db.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
            elif version != SCHEMA_VERSION:
                raise LogError(f"the data folder has format {version}, but this data-log needs {SCHEMA_VERSION}")

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def close(self):
        self.db.close()

    # ---- database access for the other parts -----------------------------

    @contextmanager
    def transaction(self):
        """All or nothing. Takes the write lock at once, so checks inside stay true."""
        self.db.execute("BEGIN IMMEDIATE")
        try:
            before = self.db.total_changes
            yield
            if self.db.total_changes != before:
                self.set_state("changes", str(self.changes() + 1))
            self.db.execute("COMMIT")
        except BaseException:
            self.db.execute("ROLLBACK")
            raise

    def run(self, sql, *values):
        self.db.execute(sql, values)

    def all(self, sql, *values, **named):
        return self.db.execute(sql, named or values).fetchall()

    def one(self, sql, *values):
        return self.db.execute(sql, values).fetchone()

    def get_state(self, key):
        row = self.one("SELECT value FROM state WHERE key = ?", key)
        return row and row["value"]

    def set_state(self, key, value):
        self.run("INSERT INTO state (key, value) VALUES (?, ?)"
                 " ON CONFLICT (key) DO UPDATE SET value = excluded.value", key, value)

    # ---- for the dashboard -------------------------------------------------

    def changes(self):
        """A number that grows with every write. Poll it to know when to refresh."""
        return int(self.get_state("changes") or 0)

    def settings(self):
        """What the user may change on the dashboard."""
        return {"paused": self.paused(), "reminders": self.config["reminders"]}

    def set_reminders(self, customer_waiting_hours, shop_waiting_hours):
        """Save the reminder times to config.json, leaving the rest as it is."""
        reminders = {
            "customer_waiting_hours": read_number("customer_waiting_hours", customer_waiting_hours),
            "shop_waiting_hours": read_number("shop_waiting_hours", shop_waiting_hours),
        }
        path = self.folder / "config.json"
        with self.transaction():
            load_config(self.folder)  # Refuse to touch a file that is not valid.
            given = json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else {}
            given["reminders"] = reminders
            partial = path.with_name(new_id("config"))
            partial.write_text(json.dumps(given, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            partial.replace(path)
            self.config = load_config(self.folder)
            self.set_state("changes", str(self.changes() + 1))
