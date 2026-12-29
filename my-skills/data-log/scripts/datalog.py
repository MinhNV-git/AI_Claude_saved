#!/usr/bin/env python3
"""Command line for the TVTask data log, used by the skills and agents.

Answering decisions, pausing, restoring and deleting are left out on purpose:
only the user does those, on the dashboard.
"""

import argparse
import json
import sys
from datetime import date, datetime, time
from pathlib import Path

# Cache files would make install.sh see an installed copy as changed.
sys.dont_write_bytecode = True

from tvlog import LogError, Store  # noqa: E402
from tvlog.base import parse_stamp  # noqa: E402
from tvlog.records import FIELDS  # noqa: E402


def show(value):
    print(json.dumps(value, ensure_ascii=False, indent=2))


def read_stdin():
    try:
        data = json.loads(sys.stdin.buffer.read().decode("utf-8-sig"))
    except ValueError as error:
        raise LogError(f"standard input is not valid JSON: {error}") from error
    if not isinstance(data, dict):
        raise LogError("standard input must be a JSON object")
    return data


def read_fields(args):
    data = read_stdin() if args.stdin else {}
    for pair in args.fields:
        key, separator, value = pair.partition("=")
        if not separator:
            raise LogError(f"expected field=value, got {pair!r}")
        data[key] = value
    return data


def call(method, data, **extra):
    """Call a store method with fields given by the caller, and explain wrong ones."""
    try:
        return method(**data, **extra)
    except TypeError as error:
        if "argument" not in str(error):
            raise
        raise LogError(str(error).partition(") ")[2] or str(error)) from error


def parser():
    root = argparse.ArgumentParser(description="Data log for the TVTask skills and agents.")
    commands = root.add_subparsers(dest="command", required=True, metavar="COMMAND")

    def command(name, text):
        return commands.add_parser(name, help=text, description=text)

    add = command("add", "Save one record")
    add.add_argument("type", choices=FIELDS)
    add.add_argument("fields", nargs="*", metavar="field=value")
    add.add_argument("--source", required=True, help="skill or agent that did the work")
    add.add_argument("--stdin", action="store_true", help="read the fields as a JSON object from standard input")
    add.add_argument("--image", action="append", default=[], metavar="FILE", help="image to keep with it; repeatable")

    void = command("void", "Cancel a wrong record; it stays in the history")
    void.add_argument("event_id")
    void.add_argument("--reason", required=True)
    void.add_argument("--source", required=True)

    for name, text in (("ask", "Ask the user for a decision (fields on standard input)"),
                       ("admin-order", "Record what a boss asked for on Zalo (fields on standard input)")):
        command(name, text).add_argument("--source", required=True)

    listing = command("decisions", "List decisions")
    listing.add_argument("--status", action="append", help="such as approved; repeatable")
    listing.add_argument("--order-id")

    start = command("start", "Take an approved decision before carrying it out")
    start.add_argument("decision_id")
    start.add_argument("--source", required=True)

    finish = command("finish", "Report how a started decision went")
    finish.add_argument("decision_id")
    finish.add_argument("--result", required=True)
    finish.add_argument("--failed", action="store_true")
    finish.add_argument("--source", required=True)

    command("admins", "Show the bosses who may give orders on Zalo, and up to when each chat was read")
    read = command("chat-read", "Save up to which message a boss chat was read and dealt with")
    read.add_argument("chat")
    read.add_argument("--until", required=True, metavar="TIME", help="time of the last message, as 2026-12-23T14:30")

    context = command("context", "Show where an order stands; read this before working on it")
    context.add_argument("order_id")

    item = command("item", "Show one item with every change and offer")
    item.add_argument("item_id")

    orders = command("orders", "List orders")
    orders.add_argument("--open", action="store_true", dest="open_only")
    orders.add_argument("--customer-code")

    command("customers", "List customers and their groups")
    group = command("find-customer", "Find the customer code of a Zalo group")
    group.add_argument("group")

    items = command("find-item", "Find items ordered before")
    items.add_argument("text")
    reorder = command("reorder", "Start a new order from an item ordered before")
    reorder.add_argument("item_id")
    reorder.add_argument("--customer-code", help="if it is for another customer")
    reorder.add_argument("--source", required=True)

    history = command("history", "List events, newest first")
    history.add_argument("--order-id")
    history.add_argument("--customer-code")
    history.add_argument("--type")
    history.add_argument("--text")
    history.add_argument("--since", type=date.fromisoformat, metavar="YYYY-MM-DD")
    history.add_argument("--limit", type=int, default=50)

    command("shops", "List shops and how they have performed")
    command("reminders", "List what has been waiting too long")
    report = command("report", "Show the report for a day")
    report.add_argument("--day", type=date.fromisoformat, default=None, metavar="YYYY-MM-DD")
    export = command("export", "Write spreadsheet files (CSV) for Excel")
    export.add_argument("--out", type=Path, required=True, metavar="FOLDER")
    command("path", "Show the data folder")
    return root


def run(args, store):
    name = args.command
    if name == "add":
        show(store.add(args.type, read_fields(args), args.source, args.image))
    elif name == "void":
        show({"event_id": store.void(args.event_id, args.source, args.reason)})
    elif name == "ask":
        show(call(store.ask, read_stdin(), source=args.source))
    elif name == "admin-order":
        show(call(store.admin_order, read_stdin(), source=args.source))
    elif name == "decisions":
        show(store.decisions(args.status, args.order_id))
    elif name == "start":
        show(store.start(args.decision_id, args.source))
    elif name == "finish":
        show(store.finish(args.decision_id, args.result, args.source, ok=not args.failed))
    elif name == "admins":
        show({"admins": store.admins(), "read_until": {
            chat: parse_stamp(until).astimezone().isoformat(timespec="minutes")
            for chat, until in store.chat_reads().items()}})
    elif name == "chat-read":
        store.set_chat_read(args.chat, args.until)
        show({"chat": args.chat, "read_until": args.until})
    elif name == "context":
        show(store.context(args.order_id))
    elif name == "item":
        show(store.item(args.item_id))
    elif name == "orders":
        show(store.orders(args.open_only, args.customer_code))
    elif name == "customers":
        show(store.customers())
    elif name == "find-customer":
        show({"customer_code": store.find_customer(args.group)})
    elif name == "find-item":
        show(store.find_items(args.text))
    elif name == "reorder":
        show(store.reorder(args.item_id, args.source, args.customer_code))
    elif name == "history":
        since = datetime.combine(args.since, time()).astimezone() if args.since else None
        show(store.history(args.order_id, args.customer_code, args.type, args.text, since, limit=args.limit))
    elif name == "shops":
        show(store.shops())
    elif name == "reminders":
        show(store.reminders())
    elif name == "report":
        show(store.daily(args.day or date.today()))
    elif name == "export":
        show([str(path) for path in store.export_csv(args.out)])
    elif name == "path":
        print(store.folder)


def main():
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    args = parser().parse_args()
    try:
        with Store() as store:
            run(args, store)
    except LogError as error:
        print(f"error ({error.code}): {error}", file=sys.stderr)
        return 1
    except OSError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
