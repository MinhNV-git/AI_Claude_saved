#!/usr/bin/env python3
"""The TVTask dashboard: a web page for this computer only, on top of data-log."""

import argparse
import hashlib
import hmac
import io
import json
import re
import secrets
import sys
import tempfile
import traceback
import webbrowser
import zipfile
from contextlib import contextmanager
from datetime import date, datetime, time, timedelta
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

SKILL = Path(__file__).resolve().parent.parent
DATA_LOG = SKILL.parent / "data-log" / "scripts"
sys.path.insert(0, str(DATA_LOG))

try:
    from tvlog import LogError, Store
    from tvlog.base import CURRENCIES
    from tvlog.decisions import AMOUNTS, NEEDED, USER
except ImportError as error:
    raise SystemExit(f"error: an up-to-date data-log skill is needed at {DATA_LOG}: {error}")

HOST = "127.0.0.1"
PORT, SAMPLE_PORT = 8765, 8766
BODY_LIMIT = 256 * 1024
PAGE_SIZE = 100
RECENT_DAYS = 7
# How urgent an order is: 0 is very urgent, 1 urgent, 2 worth a look, 3 normal.
NORMAL = 3
LEVELS = {"order_late": 0, "customer_waiting": 0, "failed": 1, "overruled": 1, "decision": 1, "issue": 1,
          "delivery_late": 1, "shop_waiting": 2}
# An order due within this many days has at least this level.
DUE_LEVELS = ((1, 0), (3, 1), (7, 2))
TYPES = {
    ".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".jpg": "image/jpeg", ".png": "image/png", ".gif": "image/gif", ".webp": "image/webp",
}
SECURITY_HEADERS = {
    "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self';"
                               " connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Cross-Origin-Resource-Policy": "same-origin",
    # Customer data must not stay in the browser's cache after it is deleted here.
    "Cache-Control": "no-store",
}
# Every other code means that the data is not in the right state for the request.
STATUS_OF_CODE = {"not_found": HTTPStatus.NOT_FOUND, "invalid": HTTPStatus.BAD_REQUEST}


# ---- what the page can read and do ------------------------------------------
# Each function gets the store, the parts of the path, and the query or the body.

def read_day(text, default=None):
    if not text:
        return default
    try:
        return date.fromisoformat(text)
    except ValueError as error:
        raise LogError(f"not a date: {text}") from error


def day_start(day):
    return datetime.combine(day, time()).astimezone() if day else None


def screen_version(store):
    """A text that differs when a screen would. Time alone can change one: a wait
    becomes too long, a decision expires, or a new day starts."""
    parts = [store.changes(), date.today().isoformat(), store.reminders(),
             [row["id"] for row in store.decisions(["waiting", "approved"])]]
    return hashlib.sha256(json.dumps(parts).encode()).hexdigest()


def get_state(store, query):
    return {"version": screen_version(store), "settings": store.settings(),
            "waiting": len(store.decisions(["waiting"])), "issues": len(store.issues()),
            "needed": NEEDED, "amounts": sorted(AMOUNTS), "currencies": CURRENCIES}


def recent(text):
    since = datetime.now().astimezone() - timedelta(days=RECENT_DAYS)
    return datetime.fromisoformat(text.replace("Z", "+00:00")) >= since


def recent_failed(store):
    return [row for row in reversed(store.decisions(["failed"])) if recent(row["finished_at"])]


def recent_overruled(store):
    return [row for row in store.overruled() if recent(row["replacement"]["answered_at"])]


def get_today(store, query):
    return {
        "waiting": store.decisions(["waiting"]),
        "working": store.decisions(["approved", "running"]),
        "failed": recent_failed(store),
        "overruled": recent_overruled(store),
        "reminders": store.reminders(),
        "issues": store.issues(),
        "daily": store.daily(read_day(query.get("day"), date.today())),
    }


def solved(store, failed):
    """Whether failed work was taken up again: by a later decision about the same
    work, or for an order with a shop, by a later purchase."""
    def same_item(row):
        return not failed["item_id"] or not row["item_id"] or row["item_id"] == failed["item_id"]

    notice = {field: failed["params"].get(field) for field in ("notice", "site")}
    if not failed["order_id"] and not notice["notice"]:
        return False  # Nothing tells which later decision is about the same work.
    for row in store.decisions(order_id=failed["order_id"]):
        if (row["id"] != failed["id"] and row["created_at"] >= failed["finished_at"] and row["status"] != "expired"
                and row["order_id"] == failed["order_id"] and row["kind"] == failed["kind"] and same_item(row)
                and all(row["params"].get(field) == value for field, value in notice.items())):
            return True
    return failed["kind"] == "order" and any(
        row["created_at"] >= failed["finished_at"] and same_item(row)
        for row in store.order(failed["order_id"])["purchases"])


def attention(store):
    """Everything that may need the user, by kind. Each row has its order_id, or None."""
    return {
        "reminders": store.reminders(),
        "decision": store.decisions(["waiting"]),
        "issue": store.issues(),
        "failed": [row for row in recent_failed(store) if not solved(store, row)],
        # Once the boss's order is carried out, or failed itself, there is nothing left to follow.
        "overruled": [row for row in recent_overruled(store) if row["replacement"]["status"] not in ("done", "failed")],
    }


def urgency(order, facts):
    """The level of an open order and the reasons for it, most urgent first."""
    if order["finished_at"]:
        return None
    reasons = [{"kind": row["kind"], "since": row["since"], "shop": row["shop"], "level": LEVELS[row["kind"]]}
               for row in facts["reminders"] if row["order_id"] == order["id"]]
    for kind in ("failed", "overruled", "decision", "issue"):
        own = [row for row in facts[kind] if row["order_id"] == order["id"]]
        if own:
            reasons.append({"kind": kind, "count": len(own), "level": LEVELS[kind]})
            if kind == "failed":
                reasons[-1]["result"] = own[0]["result"]
    if order["due_date"]:
        days = (date.fromisoformat(order["due_date"]) - date.today()).days
        level = next((level for limit, level in DUE_LEVELS if 0 <= days <= limit), None)
        if level is not None:
            reasons.append({"kind": "due", "days": days, "level": level})
    reasons.sort(key=lambda reason: reason["level"])
    return {"level": reasons[0]["level"] if reasons else NORMAL, "reasons": reasons}


def latest_photo(items):
    """A picture of what the customer wants now, or None."""
    for item in items:
        for version in reversed(item["versions"]):
            if version["images"] and not version["voided"]:
                return version["images"][0]
    return None


def get_orders(store, query):
    """All orders, the open ones first and by urgency, then by the nearest due date."""
    facts = attention(store)
    orders = store.orders()
    for order in orders:
        order["urgency"] = urgency(order, facts)
        if order["urgency"]:
            details = store.order(order["id"])
            order["brief"], order["photo"] = details["brief"], latest_photo(details["items"])
    orders.sort(key=lambda order: (order["urgency"]["level"], order["due_date"] or "9999")
                if order["urgency"] else (NORMAL + 1, ""))
    return {"orders": orders, "loose": sum(not row["order_id"] for rows in facts.values() for row in rows)}


def get_customers(store, query):
    return {"customers": store.customers(), "orders": store.orders()}


def get_order(store, query, order_id):
    order = store.order(order_id)
    shops = {shop["id"]: shop for shop in store.shops()}
    for item in order["items"]:
        for offer in item["offers"]:
            offer["shop_profile"] = {key: shops[offer["shop_id"]][key] for key in ("reply_hours", "purchases", "late")}
    order["urgency"] = urgency(order, attention(store))
    return order


def get_history(store, query):
    until = read_day(query.get("until"))
    before = query.get("before")
    if before and not before.isdigit():
        raise LogError("before must be a number")
    rows = store.history(
        order_id=query.get("order_id"), customer_code=query.get("customer"), kind=query.get("kind"),
        text=query.get("text"), since=day_start(read_day(query.get("since"))),
        until=day_start(until + timedelta(days=1)) if until else None,
        limit=PAGE_SIZE + 1, before=int(before) if before else None)
    return {"events": rows[:PAGE_SIZE], "more": len(rows) > PAGE_SIZE}


def post_answer(store, body, decision_id):
    return store.answer(
        decision_id, body.get("revision"), approve=body.get("approve") is True, choice=body.get("choice"),
        params=body.get("params"), note=body.get("note") or None)


def post_paused(store, body):
    if not isinstance(body.get("paused"), bool):
        raise LogError("paused must be true or false")
    store.set_paused(body["paused"])


def post_reminders(store, body):
    store.set_reminders(body.get("customer_waiting_hours"), body.get("shop_waiting_hours"))


def post_resolve(store, body, issue_id):
    return store.add("issue_resolved", {"issue_id": issue_id, "resolution": body.get("resolution")}, USER)


READS = [
    (r"/api/state", get_state),
    (r"/api/today", get_today),
    (r"/api/customers", get_customers),
    (r"/api/orders", get_orders),
    (r"/api/orders/([^/]+)", get_order),
    (r"/api/orders/([^/]+)/receiver", lambda store, query, order_id: store.receiver(order_id)),
    (r"/api/items", lambda store, query: store.find_items(query.get("text", ""))[:50]),
    (r"/api/shops", lambda store, query: store.shops()),
    (r"/api/shops/([^/]+)", lambda store, query, shop_id: store.shop(shop_id)),
    (r"/api/history", get_history),
    (r"/api/trash", lambda store, query: store.trash()),
]
WRITES = [
    (r"/api/decisions/([^/]+)/answer", post_answer),
    (r"/api/paused", post_paused),
    (r"/api/reminders", post_reminders),
    (r"/api/issues/([^/]+)/resolve", post_resolve),
    (r"/api/events/([^/]+)/void", lambda store, body, event_id: store.void(event_id, USER, body.get("reason"))),
    (r"/api/items/([^/]+)/reorder", lambda store, body, item_id: store.reorder(item_id, USER)),
    (r"/api/orders/([^/]+)/restore", lambda store, body, order_id: store.restore(order_id)),
    (r"/api/orders/([^/]+)/purge", lambda store, body, order_id: store.purge(order_id, body.get("confirm"))),
    (r"/api/customers/([^/]+)/delete", lambda store, body, code: store.delete_customer(code)),
]


def find_route(routes, path):
    for pattern, action in routes:
        match = re.fullmatch(pattern, path)
        if match:
            return action, [unquote(part) for part in match.groups()]
    return None, []


# ---- the server ---------------------------------------------------------------

class Refused(Exception):
    def __init__(self, status, code):
        super().__init__(code)
        self.status, self.code = status, code


class Dashboard(ThreadingHTTPServer):
    daemon_threads = True
    # On Windows, reuse would let a second server take over a port in use.
    allow_reuse_address = sys.platform != "win32"

    def __init__(self, port, folder=None, sample=False):
        super().__init__((HOST, port), Handler)
        self.folder, self.sample = folder, sample
        self.key = secrets.token_urlsafe(32)
        self.port = self.server_address[1]
        self.cookie = f"tvtask_{self.port}"
        self.hosts = {f"{name}:{self.port}" for name in (HOST, "localhost")}
        self.files = {f"/{path.name}": path for path in (SKILL / "web").iterdir() if path.suffix in TYPES}
        self.files["/"] = self.files["/index.html"]

    @property
    def url(self):
        return f"http://{HOST}:{self.port}/"


class Handler(BaseHTTPRequestHandler):
    server_version, sys_version = "TVTask", ""
    timeout = 30

    def do_GET(self):
        self.respond(self.read)

    def do_POST(self):
        self.respond(self.write)

    def respond(self, action):
        try:
            # A page on another site could point its own name at this computer.
            if self.headers.get("Host") not in self.server.hosts:
                raise Refused(HTTPStatus.FORBIDDEN, "host")
            action(urlsplit(self.path))
        except Refused as refused:
            self.send_json({"error": refused.code}, refused.status)
        except LogError as problem:
            self.send_json({"error": problem.code, "message": str(problem)},
                           STATUS_OF_CODE.get(problem.code, HTTPStatus.CONFLICT))
        except (BrokenPipeError, ConnectionResetError, TimeoutError):
            pass
        except Exception:
            traceback.print_exc()
            self.send_json({"error": "server"}, HTTPStatus.INTERNAL_SERVER_ERROR)

    def read(self, address):
        query = {key: values[-1] for key, values in parse_qs(address.query).items()}
        if address.path == "/" and "key" in query:
            return self.sign_in(query["key"])
        if address.path in self.server.files:
            path = self.server.files[address.path]
            return self.send(path.read_bytes(), TYPES[path.suffix])
        self.check_signed_in()
        if address.path == "/api/export":
            return self.export()
        image = re.fullmatch(r"/images/([^/]+)", address.path)
        with self.store() as store:
            if image:
                path = store.image_path(unquote(image.group(1)))
                return self.send(path.read_bytes(), TYPES[path.suffix])
            action, parts = find_route(READS, address.path)
            if not action:
                raise Refused(HTTPStatus.NOT_FOUND, "not_found")
            result = action(store, query, *parts)
        if action is get_state:
            result["sample"] = self.server.sample
        self.send_json(result)

    def write(self, address):
        self.check_signed_in()
        # Another site can make the browser send a plain form here, but not JSON
        # with this header, and it cannot hide its own origin.
        if (self.headers.get("Origin") not in {f"http://{host}" for host in self.server.hosts}
                or self.headers.get("X-TVTask") != "1"
                or self.headers.get_content_type() != "application/json"):
            raise Refused(HTTPStatus.FORBIDDEN, "origin")
        size = self.headers.get("Content-Length", "")
        if not size.isdigit() or int(size) > BODY_LIMIT:
            raise Refused(HTTPStatus.REQUEST_ENTITY_TOO_LARGE, "invalid")
        try:
            body = json.loads(self.rfile.read(int(size)).decode("utf-8"))
        except ValueError as error:
            raise LogError(f"not valid JSON: {error}") from error
        if not isinstance(body, dict):
            raise LogError("the body must be a JSON object")
        action, parts = find_route(WRITES, address.path)
        if not action:
            raise Refused(HTTPStatus.NOT_FOUND, "not_found")
        with self.store() as store:
            result = action(store, body, *parts)
        self.send_json(result)

    def store(self):
        return Store(self.server.folder)

    # ---- signing in ----

    def sign_in(self, key):
        if not hmac.compare_digest(key.encode(), self.server.key.encode()):
            raise Refused(HTTPStatus.UNAUTHORIZED, "signed_out")
        self.send(b"", "text/plain", HTTPStatus.SEE_OTHER, {
            "Location": "/",
            "Set-Cookie": f"{self.server.cookie}={key}; HttpOnly; SameSite=Strict; Path=/",
        })

    def check_signed_in(self):
        pairs = (part.strip().partition("=") for part in self.headers.get("Cookie", "").split(";"))
        given = next((value for name, _, value in pairs if name == self.server.cookie), "")
        if not hmac.compare_digest(given.encode(), self.server.key.encode()):
            raise Refused(HTTPStatus.UNAUTHORIZED, "signed_out")

    # ---- answering ----

    def export(self):
        content = io.BytesIO()
        with tempfile.TemporaryDirectory() as folder, self.store() as store:
            with zipfile.ZipFile(content, "w", zipfile.ZIP_DEFLATED) as archive:
                for path in store.export_csv(Path(folder)):
                    archive.write(path, path.name)
        self.send(content.getvalue(), "application/zip", headers={
            "Content-Disposition": f'attachment; filename="tvtask-{date.today().isoformat()}.zip"'})

    def send_json(self, value, status=HTTPStatus.OK):
        self.send(json.dumps(value, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8", status)

    def send(self, content, content_type, status=HTTPStatus.OK, headers=None):
        self.send_response(status)
        for name, value in {**SECURITY_HEADERS, "Content-Type": content_type,
                            "Content-Length": str(len(content)), **(headers or {})}.items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(content)

    def log_message(self, *_):
        """Stay quiet: addresses hold customer codes, and the first one holds the key."""


@contextmanager
def sample_folder():
    from tvlog.sample import fill
    with tempfile.TemporaryDirectory(prefix="tvtask-sample-") as name:
        with Store(Path(name)) as store:
            fill(store)
        yield Path(name)


def serve(port, no_open, folder=None, sample=False):
    try:
        server = Dashboard(port, folder, sample)
    except OSError as error:
        raise SystemExit(
            f"error: cannot use port {port}: {error}\nThe dashboard may already be running. Try"
            f" http://{HOST}:{port}/ in the browser it was opened in, or choose another --port.")
    address = f"{server.url}?key={server.key}"
    print(f"Dashboard: {address}\nPress Ctrl+C to stop.", flush=True)
    if not no_open:
        webbrowser.open(address)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


def main():
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sample", action="store_true", help="show made-up data; the real data is left alone")
    parser.add_argument("--port", type=int, help=f"default: {PORT}, or {SAMPLE_PORT} with --sample")
    parser.add_argument("--no-open", action="store_true", help="only print the address")
    args = parser.parse_args()
    port = args.port if args.port is not None else SAMPLE_PORT if args.sample else PORT
    try:
        if args.sample:
            with sample_folder() as folder:
                serve(port, args.no_open, folder, sample=True)
        else:
            Store().close()  # Report a problem with the data before the page opens.
            serve(port, args.no_open)
    except LogError as error:
        raise SystemExit(f"error: {error}")


if __name__ == "__main__":
    main()
