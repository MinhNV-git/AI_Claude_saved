"""Questions for the user, their answers, and orders from the bosses on Zalo.

A decision moves waiting -> approved -> running -> done or failed. It can also
end as rejected, expired, or replaced (a boss decided otherwise).
"""

import json
import re
from datetime import timedelta

from .base import (
    CURRENCIES, LogError, new_id, parse_stamp, read_currency, read_number, read_time, stamp, to_json, utc_now,
)

KINDS = ("quote", "deal", "order", "reply", "cancel", "other")
# What must be known before the work can start.
NEEDED = {
    "quote": ("price", "currency", "quantity"),
    "deal": ("shop", "quantity", "target_price", "currency"),
    "order": ("shop", "variant", "quantity", "price", "currency"),
    "reply": ("to", "text"),
    "cancel": (),
    "other": (),
}
AMOUNTS = {"price", "quantity", "min_price", "target_price", "limit_price", "ship_fee", "total"}
PRICES = AMOUNTS - {"quantity"}
ACTIVE = ("waiting", "approved", "running")
USER = "user"


def _params(params):
    if not isinstance(params, dict):
        raise LogError("params must be a JSON object")
    for field, value in params.items():
        if not isinstance(value, (str, int, float)) or isinstance(value, bool):
            raise LogError(f"{field} must be text or a number")
    params = {field: value for field, value in params.items() if value != ""}
    for field, value in params.items():
        if field in AMOUNTS:
            params[field] = read_number(field, value)
        elif field == "currency":
            params[field] = read_currency(value)
    return params


def _words(quote):
    """The words of a message without case, spacing or punctuation, to recognize it when read again."""
    return " ".join(re.findall(r"\w+", quote.casefold())) or quote.strip()


def _check_currency(params):
    if PRICES & set(params) and not params.get("currency"):
        raise LogError(f"a price needs its currency: {' or '.join(CURRENCIES)}")


def _check_amounts(params):
    _check_currency(params)
    if params.get("min_price", 0) > params.get("price", float("inf")):
        raise LogError("min_price cannot be higher than price")


def _check_file(before, after):
    """A file already holds its amounts, so they cannot change unless the file does."""
    changed = {field for field in AMOUNTS | {"currency", "file"} if before.get(field) != after.get(field)}
    if before.get("file") and before.get("file") == after.get("file") and changed:
        raise LogError(f"{', '.join(sorted(changed))} must stay as in the file; make a new file instead")


def _check_complete(kind, params):
    missing = [field for field in NEEDED[kind] if params.get(field) in (None, "")]
    if missing:
        raise LogError(f"{kind} needs: {', '.join(missing)}")
    _check_amounts(params)


class Decisions:
    """Mixed into Store."""

    # ---- asking --------------------------------------------------------

    def ask(self, kind, question, options, source, order_id=None, item_id=None, context=None,
            recommended=None, params=None, hours=None):
        """Put a question to the user. `options` is a list of {"label", "params"?}."""
        if kind not in KINDS:
            raise LogError(f"kind must be one of: {', '.join(KINDS)}")
        if not question or not str(question).strip():
            raise LogError("a decision needs a question")
        if not isinstance(options, list):
            raise LogError("options must be a list")
        for option in options:
            if not isinstance(option, dict) or not option.get("label") or set(option) - {"label", "params"}:
                raise LogError('each option must look like {"label": "...", "params": {}}')
            option["params"] = _params(option.get("params") or {})
        if recommended is not None and (
                isinstance(recommended, bool) or not isinstance(recommended, int)
                or not 0 <= recommended < len(options)):
            raise LogError("recommended must be the position of an option, starting at 0")
        params = _params(params or {})
        for choice in options or [{"params": {}}]:
            merged = {**params, **choice["params"]}
            _check_amounts(merged)
            _check_file(params, merged)
        now = utc_now()
        expires = stamp(now + timedelta(hours=read_number("hours", hours))) if hours is not None else None
        with self.transaction():
            order_id = self._scope(kind, order_id, item_id)
            decision_id = new_id("de")
            self.run(
                "INSERT INTO decisions (id, kind, order_id, item_id, question, context, options, recommended, params,"
                " status, created_at, expires_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'waiting', ?, ?)",
                decision_id, kind, order_id, item_id, str(question).strip(), context, to_json(options), recommended,
                to_json(params), stamp(now), expires)
            self._event("decision", source, question, {"kind": kind}, ref=decision_id, order_id=order_id)
        return self.decision(decision_id)

    def _scope(self, kind, order_id, item_id):
        if item_id:
            item = self._item(item_id)
            if order_id and order_id != item["order_id"]:
                raise LogError(f"item {item_id} is not in order {order_id}")
            order_id = item["order_id"]
        if order_id:
            order = self._order(order_id)
            if order["finished_at"] and kind in ("quote", "deal", "order", "cancel"):
                raise LogError(f"order {order_id} is already {order['status']}")
        elif kind not in ("reply", "other"):
            raise LogError(f"{kind} needs an order_id")
        return order_id

    # ---- answering -----------------------------------------------------

    def answer(self, decision_id, revision, approve=True, choice=None, params=None, note=None):
        """The user's answer, from the dashboard. Not for skills or agents."""
        with self.transaction():
            self._expire()
            row = self._decision(decision_id)
            if row["status"] != "waiting" or row["revision"] != revision:
                raise LogError(f"decision {decision_id} changed since it was shown; it is now {row['status']}", "stale")
            merged = json.loads(row["params"])
            if approve:
                options = json.loads(row["options"])
                if choice is not None:
                    if isinstance(choice, bool) or not isinstance(choice, int) or not 0 <= choice < len(options):
                        raise LogError("choice must be the position of an option, starting at 0")
                    merged.update(options[choice]["params"])
                shown = dict(merged)
                merged.update(_params(params or {}))
                if shown.get("file") and merged.get("file") != shown["file"]:
                    raise LogError("the file cannot be changed here; reject this and ask for a new one")
                _check_file(shown, merged)
                _check_complete(row["kind"], merged)
                higher = self._higher(row, merged, None)
                if higher:
                    raise LogError(f"{higher['answered_by']} already decided this: {higher['quote']}", "conflict")
            status = "approved" if approve else "rejected"
            self.run(
                "UPDATE decisions SET status = ?, params = ?, answered_by = ?, answered_at = ?, answer = ?,"
                " revision = revision + 1 WHERE id = ?", status, to_json(merged), USER, stamp(utc_now()),
                to_json({"choice": choice, "note": note}), decision_id)
            self._event("decision_answer", USER, f"{status}: {row['question']}", {"note": note},
                        ref=decision_id, order_id=row["order_id"])
        return self.decision(decision_id)

    # ---- bosses --------------------------------------------------------

    def admins(self):
        """The bosses in config.json, highest priority first."""
        admins = self.config["admins"]
        seen = set()
        if not isinstance(admins, list):
            raise LogError("admins in config.json must be a list")
        for admin in admins:
            if not isinstance(admin, dict):
                raise LogError("each admin in config.json must be an object")
            name, priority = admin.get("id"), admin.get("priority")
            if not isinstance(name, str) or not name or name == USER:
                raise LogError("each admin in config.json needs an id, such as admin1")
            if isinstance(priority, bool) or not isinstance(priority, int) or priority < 1:
                raise LogError(f"{name} needs a priority of 1 or more; 1 is the highest")
            if name in seen or priority in seen:
                raise LogError(f"{name}: each admin needs its own id and priority")
            seen.update((name, priority))
            if not isinstance(admin.get("chats"), list) or not isinstance(admin.get("can"), list):
                raise LogError(f"{name} needs the lists chats and can")
            if set(admin["can"]) - set(KINDS[:-1]):
                raise LogError(f"{name}: can may hold {', '.join(KINDS[:-1])}")
        return sorted(admins, key=lambda admin: admin["priority"])

    def admin_order(self, admin_id, chat, sent_at, quote, tasks, source, second_message=False):
        """Record one message of a boss on Zalo and the work it asks for.

        `tasks` holds everything the message asks for, each as {"kind",
        "order_id"?, "item_id"?, "params", "mode"?}. Either all of it is saved,
        as approved decisions, or nothing is. Reading a message again changes
        nothing. `mode` says how a task relates to earlier work it could
        repeat: "add" (as well) or "replace" (instead).
        """
        admin = next((admin for admin in self.admins() if admin["id"] == admin_id), None)
        if not admin:
            raise LogError(f"{admin_id} is not in the admins list of config.json", "not_found")
        if chat not in admin["chats"]:
            raise LogError(f"{admin_id} may not give orders in the chat {chat!r}")
        if not isinstance(quote, str) or not quote.strip():
            raise LogError("quote is needed: the boss's own words")
        if not isinstance(tasks, list) or not tasks or not all(isinstance(task, dict) for task in tasks):
            raise LogError("tasks must be a list with everything the message asks for")
        # Zalo shows minutes, so seconds would only make the same message look new.
        sent = read_time("sent_at", sent_at).replace(second=0, microsecond=0)
        with self.transaction():
            self._expire()
            known = self._known_message(admin_id, chat, stamp(sent), quote, second_message)
            if known:
                rows = self.all("SELECT id FROM decisions WHERE message_id = ? ORDER BY rowid", known)
                return {"already_recorded": True, "decisions": [self.decision(row["id"]) for row in rows],
                        "replaced": []}
            expires = sent + timedelta(hours=self._max_age())
            if expires <= utc_now():
                raise LogError("this message is too old to act on; ask the boss to confirm it", "stale")
            message_id = new_id("am")
            self.run("INSERT INTO admin_messages (id, admin_id, chat, sent_at, words) VALUES (?, ?, ?, ?, ?)",
                     message_id, admin_id, chat, stamp(sent), _words(quote))
            message = {"id": message_id, "chat": chat, "sent_at": stamp(sent), "quote": quote.strip(),
                       "expires_at": stamp(expires)}
            replaced, saved = [], []
            for task in tasks:
                decision_id, gone = self._save_task(admin, message, task, source)
                saved.append(decision_id)
                replaced += gone
            return {"already_recorded": False, "decisions": [self.decision(row) for row in saved],
                    "replaced": [self.decision(row) for row in replaced]}

    def _known_message(self, admin_id, chat, sent, quote, second_message):
        same_minute = self.all("SELECT id, words FROM admin_messages WHERE admin_id = ? AND chat = ? AND sent_at = ?",
                               admin_id, chat, sent)
        for row in same_minute:
            if row["words"] == _words(quote):
                return row["id"]
        if same_minute and not second_message:
            raise LogError(
                f"a message of {admin_id} from this minute is already recorded, with other words:"
                f" {same_minute[0]['words']!r}. If this is the same message, do nothing. If it is another one,"
                " record it with second_message: true", "unclear")
        return None

    def _save_task(self, admin, message, task, source):
        """Save one task. Returns its id and the ids of the decisions it replaced."""
        unknown = set(task) - {"kind", "order_id", "item_id", "params", "mode"}
        if unknown:
            raise LogError(f"unknown field for a task: {', '.join(sorted(unknown))}")
        kind, item_id, mode = task.get("kind"), task.get("item_id"), task.get("mode")
        if kind not in admin["can"]:
            raise LogError(f"{admin['id']} may not ask for: {kind}")
        if mode not in (None, "add", "replace"):
            raise LogError("mode must be add or replace")
        params = _params(task.get("params") or {})
        _check_complete(kind, params)
        row = {"kind": kind, "order_id": self._scope(kind, task.get("order_id"), item_id), "item_id": item_id}
        higher = self._higher(row, params, admin["priority"])
        if higher:
            raise LogError(f"{higher['answered_by']} has priority and already decided: {higher['quote']}", "conflict")
        related = [other for other in self._related(row, params, ACTIVE + ("done",))
                   if other["message_id"] != message["id"]]
        newer = [other for other in related
                 if other["answered_by"] == admin["id"] and other["sent_at"] > message["sent_at"]]
        if newer and mode != "add":
            raise LogError(f"{admin['id']} sent a newer order: {newer[0]['quote']}", "stale")
        replaced = []
        for other in related:
            # Only work of the same kind can come on top of other work; a cancel cannot.
            adds = mode == "add" and kind == other["kind"] != "cancel"
            if not adds:
                self._check_repeat(other, kind, admin["id"], mode)
            if other["status"] == "waiting" or (other["status"] == "approved" and not adds):
                replaced.append(other["id"])
        decision_id = new_id("de")
        self.run(
            "INSERT INTO decisions (id, kind, order_id, item_id, question, options, params, status, created_at,"
            " expires_at, answered_by, answered_at, chat, sent_at, quote, message_id)"
            " VALUES (?, ?, ?, ?, ?, '[]', ?, 'approved', ?, ?, ?, ?, ?, ?, ?, ?)",
            decision_id, kind, row["order_id"], item_id, message["quote"], to_json(params), stamp(utc_now()),
            message["expires_at"], admin["id"], stamp(utc_now()), message["chat"], message["sent_at"],
            message["quote"], message["id"])
        for other in replaced:
            self.run("UPDATE decisions SET status = 'replaced', replaced_by = ?, revision = revision + 1 WHERE id = ?",
                     decision_id, other)
        self._event("admin_order", source, f"{admin['id']}: {message['quote']}", {"kind": kind, **params},
                    ref=decision_id, order_id=row["order_id"])
        return decision_id, replaced

    def _check_repeat(self, other, kind, admin_id, mode):
        """Refuse a task that might repeat, or come too late for, earlier work."""
        what = f"{other['id']} ({other['question']}, {other['params']})"
        if other["status"] == "running":
            raise LogError(f"{what} is being carried out. Finish that first, then record this message", "running")
        if other["status"] == "waiting" or kind != other["kind"] or kind == "cancel":
            return
        if other["status"] == "done":
            if kind != "order" or other["answered_at"] < self._recent():
                return
            if mode == "replace":
                raise LogError(f"{what} was already placed and cannot be replaced. Tell the boss", "conflict")
        elif other["answered_by"] != admin_id or mode == "replace":
            return
        raise LogError(
            f"this may repeat {what}. Set mode to add if the boss wants both, or to replace if this comes instead."
            " If you cannot tell, ask the boss", "unclear")

    def _max_age(self):
        return read_number("admin_message_max_age_hours", self.config["admin_message_max_age_hours"])

    def _recent(self):
        return stamp(utc_now() - timedelta(hours=self._max_age()))

    # ---- which messages were read ----------------------------------------

    def chat_reads(self):
        """Up to which time each boss chat was read. Without an entry: never."""
        return {row["chat"]: row["read_until"] for row in self.all("SELECT * FROM chat_reads")}

    def set_chat_read(self, chat, until):
        """Save the time of the last message that was read and dealt with."""
        if not any(chat in admin["chats"] for admin in self.admins()):
            raise LogError(f"{chat!r} is not a chat of any admin in config.json", "not_found")
        moment = stamp(read_time("until", until))
        with self.transaction():
            self.run("INSERT INTO chat_reads (chat, read_until) VALUES (?, ?) ON CONFLICT (chat)"
                     " DO UPDATE SET read_until = MAX(read_until, excluded.read_until)", chat, moment)
        return self.chat_reads()[chat]

    def _rank(self, name):
        """Lower is stronger. The user comes after every boss."""
        return next((admin["priority"] for admin in self.admins() if admin["id"] == name), float("inf"))

    def _related(self, row, params, statuses):
        """Decisions about the same work, which cannot stand next to this one."""
        if row["kind"] in ("reply", "other") or not row["order_id"]:
            return []
        marks = ", ".join("?" * len(statuses))
        found = []
        for other in self.all(f"SELECT * FROM decisions WHERE order_id = ? AND status IN ({marks})",
                              row["order_id"], *statuses):
            if other["id"] == row.get("id") or other["kind"] in ("reply", "other"):
                continue
            same_item = not row["item_id"] or not other["item_id"] or row["item_id"] == other["item_id"]
            if "cancel" in (row["kind"], other["kind"]):
                related = same_item
            else:
                related = same_item and other["kind"] == row["kind"]
                if row["kind"] == "deal":
                    # Deals with different shops can go on side by side.
                    related = related and json.loads(other["params"]).get("shop") == params.get("shop")
            if related:
                found.append(other)
        return found

    def _higher(self, row, params, priority):
        """A recent decision about the same work by someone with a higher priority."""
        rank = float("inf") if priority is None else priority
        return next((
            other for other in self._related(row, params, ("approved", "running", "done"))
            if other["answered_by"] and self._rank(other["answered_by"]) < rank
            and (other["status"] != "done" or other["answered_at"] >= self._recent())), None)

    # ---- carrying out --------------------------------------------------

    def start(self, decision_id, source):
        """Take an approved decision, so that it is carried out only once."""
        with self.transaction():
            self._expire()
            if self.paused():
                raise LogError("the user paused the AI; do not carry out anything", "paused")
            row = self._decision(decision_id)
            if row["status"] != "approved":
                raise LogError(f"decision {decision_id} is {row['status']}, not approved", "stale")
            self.run("UPDATE decisions SET status = 'running', started_at = ?, revision = revision + 1 WHERE id = ?",
                     stamp(utc_now()), decision_id)
            self._event("decision_start", source, row["question"], {}, ref=decision_id, order_id=row["order_id"])
        return self.decision(decision_id)

    def finish(self, decision_id, result, source, ok=True):
        if not result or not result.strip():
            raise LogError("say what the result was")
        with self.transaction():
            row = self._decision(decision_id)
            if row["status"] != "running":
                raise LogError(f"decision {decision_id} is {row['status']}, not running", "stale")
            self.run(
                "UPDATE decisions SET status = ?, result = ?, finished_at = ?, revision = revision + 1 WHERE id = ?",
                "done" if ok else "failed", result.strip(), stamp(utc_now()), decision_id)
            self._event("decision_result", source, result.strip(), {"ok": ok}, ref=decision_id,
                        order_id=row["order_id"])
        return self.decision(decision_id)

    def paused(self):
        return self.get_state("paused") == "1"

    def set_paused(self, paused):
        """The user's stop button, from the dashboard."""
        with self.transaction():
            self.set_state("paused", "1" if paused else "0")
            self._event("paused" if paused else "resumed", USER, "AI paused" if paused else "AI resumed", {})

    # ---- reading -------------------------------------------------------

    def _expire(self):
        self.run("UPDATE decisions SET status = 'expired', revision = revision + 1"
                 " WHERE status IN ('waiting', 'approved') AND expires_at <= ?", stamp(utc_now()))

    def _decision(self, decision_id):
        row = self.one("SELECT * FROM decisions WHERE id = ?", decision_id)
        if not row:
            raise LogError(f"no decision {decision_id}", "not_found")
        if row["order_id"]:
            self._order(row["order_id"])
        return row

    def _shown(self, row):
        row = dict(row)
        row.pop("message_id")
        for field in ("options", "params", "answer"):
            row[field] = json.loads(row[field]) if row[field] else None
        if row["status"] in ("waiting", "approved") and row["expires_at"] and (
                parse_stamp(row["expires_at"]) <= utc_now()):
            row["status"] = "expired"
        return row

    def decision(self, decision_id):
        return self._shown(self._decision(decision_id))

    def decisions(self, statuses=None, order_id=None):
        """Decisions, oldest first. `statuses` is a list, such as ["waiting"]."""
        rows = self.all(
            "SELECT d.* FROM decisions d LEFT JOIN orders o ON o.id = d.order_id"
            " WHERE o.trashed_at IS NULL AND (? IS NULL OR d.order_id = ?) ORDER BY d.created_at", order_id, order_id)
        shown = [self._shown(row) for row in rows]
        return [row for row in shown if statuses is None or row["status"] in statuses]

    def overruled(self):
        """The user's own approvals that a boss replaced, newest first."""
        return [
            {**row, "replacement": self.decision(row["replaced_by"])}
            for row in reversed(self.decisions(["replaced"])) if row["answered_by"] == USER]
