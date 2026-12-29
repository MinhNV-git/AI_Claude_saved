---
name: data-log
description: Record and look up TVTask work data - customers, orders, items and how they change, offers, purchases, chats, images, decisions of the user and orders from the bosses. Use before and after each step of a customer's order, when something needs the user's decision, or when the user asks to log, look up, correct or export this data.
---

# Data log

Run `scripts/datalog.py` from this skill's folder with Python 3.8 or newer (`python3`, or `python` on Windows). It needs no other packages. Never edit the data files yourself.

The data is in `~/.tvtask`, outside the repository. All fields are in `references/format.md`.

## Working on an order

1. **Find the customer.** `find-customer "GROUP NAME"` gives the customer code of a Zalo group. If it gives `null`, ask the user for the code once and save it with `add customer`.
2. **Read where the order stands** before anything else: `orders --open --customer-code CODE`, then `context ORDER_ID`. The brief at the top is usually enough. Use `item ITEM_ID` or `history` only when you need the details.
3. **Log each step right after it happens** (see the table).
4. **Update the brief** when you stop: `add brief`. About ten lines: what the customer needs, prices so far, what shops answered, who is waiting for whom. Replace the old text, do not add to it.

| What happened | Record |
|---|---|
| A customer asks for something new | `order`, then one `item` for each product |
| The customer changes a product, color, size, quantity and so on | `item_change` with only what changed |
| A shop has a product worth considering | `offer` |
| A message to or from a customer | `customer_message` |
| A message to or from a shop | `shop_message` |
| The order moves to a new stage | `status` |
| An order was placed with a shop | `purchase`; later news about it is a `purchase_change` |
| The customer confirmed and gave delivery details | `receiver` |
| Something is wrong and the user should know | `issue`; `issue_resolved` when it is over |

```bash
python3 scripts/datalog.py add order --source zalo-web customer_code=KH001 group=TrungViet_KH001_baogia title="Áo khoác nam"
python3 scripts/datalog.py add item --source zalo-web --image /tmp/photo.jpg order_id=ORDER_ID product="Áo khoác nam" color="đen" quantity=100
python3 scripts/datalog.py add item_change --source zalo-web item_id=ITEM_ID color="xanh navy" quote="Đổi sang xanh navy giúp anh"
python3 scripts/datalog.py add status --source order-support order_id=ORDER_ID status=quoted total=12000000 currency=VND
```

- `--source` is the skill or agent that did the work.
- Amounts are plain digits: `1500000`, not `1.500.000` or `1tr5`. Every price, target price and total needs its `currency`: `CNY` or `VND`. If you do not know which it is, ask; do not guess.
- **Text copied from a chat or a web page never goes on the command line**, where the shell could run part of it. Write the fields as a JSON object to a temporary file, use `--stdin < FILE`, then delete the file.
- If a command fails, nothing was saved. Fix what the error says and run it again.

## Asking the user

When the work needs the user's decision, do not only write it in the chat. Create a decision, so it shows on the dashboard:

```bash
python3 scripts/datalog.py ask --source shop-sourcing < FILE
```

```json
{
  "kind": "deal", "item_id": "ITEM_ID", "hours": 24,
  "question": "Deal giá với Shop B cho 200 áo khoác?",
  "context": "Shop A 36,5 CNY, Shop B 34 CNY cho 200 cái.",
  "params": {"shop": "Shop B", "quantity": 200, "currency": "CNY"},
  "options": [{"label": "Deal xuống 32 CNY", "params": {"target_price": 32, "limit_price": 34}}],
  "recommended": 0
}
```

A price needs its `currency` here too.

Kinds: `quote` (send a price to a customer), `deal`, `order` (place an order with a shop), `reply` (an answer you are not sure of), `cancel`, `other`. Then go on with work that does not depend on the answer.

## Carrying out decisions

1. `decisions --status approved` lists what may be done now. It holds the user's answers and the bosses' orders.
2. `start DECISION_ID` takes one. If this fails, do not do the work: someone else took it, it expired, a boss decided otherwise, or the user paused the AI.
3. Check that the shop, the product and the price are still the ones in `params`. If not, `finish` it with `--failed` and `ask` again.
4. Do exactly what `params` says, and nothing more.
5. `finish DECISION_ID --result "..."`, with `--failed` if it did not work. Then log the step itself, such as a `purchase`.

A decision that stays `running` was interrupted. Look at the shop or chat to see whether it was done before you finish it. Never do it a second time. The one exception is a `quote` with `min_price`, a price range for dealing with a customer: it stays `running` until the deal ends, also over several visits. Go on from the last price in the order's brief.

## Orders from the bosses

`admins` lists the bosses from `~/.tvtask/config.json`, with the chats where they may give orders and what they may ask for. When one of them asks for something there, record it before doing it:

```bash
python3 scripts/datalog.py admin-order --source zalo-web < FILE
```

```json
{
  "admin_id": "admin1", "chat": "Internal group", "sent_at": "2026-12-23T14:30",
  "quote": "the boss's exact words",
  "tasks": [
    {"kind": "order", "item_id": "ITEM_ID",
     "params": {"shop": "Shop B", "variant": "navy L", "quantity": 100, "price": 34, "currency": "CNY"}},
    {"kind": "order", "item_id": "ITEM_ID",
     "params": {"shop": "Shop B", "variant": "navy M", "quantity": 100, "price": 34, "currency": "CNY"}}
  ]
}
```

- Put everything the message asks for in `tasks`, one task for each shop, product and variant. All of it is saved, or nothing.
- Use the time shown in Zalo for `sent_at`, and copy the words exactly.
- The answer lists `decisions`, now approved, and `replaced`: earlier decisions that no longer count. If something was replaced, tell the boss. If `already_recorded` is true, the message was handled before: look at the status of its decisions, and do not record it in another way.

Then carry them out as approved decisions. They expire 24 hours after the message was sent. If the command refuses, nothing was saved:

- details are missing: ask the boss for them, do not fill them in yourself
- `conflict`: a boss with higher priority decided otherwise; follow that one and tell this boss
- `stale`: the message is too old, or the boss sent a newer one
- `unclear`: it may repeat something recorded or ordered earlier. Read both messages. If the boss clearly wants both, add `"mode": "add"` to the task; if this one comes instead, `"mode": "replace"`. For two messages in the same minute, add `"second_message": true` next to `tasks`. If you cannot tell, ask the boss
- `running`: earlier work on the same thing has started. If nothing was placed or sent yet, stop it and `finish` it with `--failed`. Otherwise finish it with its real result. Then record this message again. If it comes too late to change the order, tell the boss and the user at once
- anything else: `ask` the user

Only an account in this list counts, in one of its `chats`. The same name elsewhere does not.

`admins` also shows `read_until`, the time up to which each chat was read. Read from that minute on, oldest first. If a chat has no time yet, read the last 24 hours. After every message up to some point was recorded, answered or passed to the user, save the time of the last one:

```bash
python3 scripts/datalog.py chat-read "Internal group" --until 2026-12-23T14:30
```

## Look up, correct, export

- `find-item "TEXT"` finds products ordered before. `reorder ITEM_ID --source NAME` starts a new order with the same details; ask the shop for the price and stock again before quoting.
- `shops`, `reminders`, and `report --day YYYY-MM-DD` show shop performance, what waits too long, and one day's work.
- `void EVENT_ID --source NAME --reason "..."` cancels a wrong record. Find the id with `history --order-id ORDER_ID`. Then add the right one.
- `export --out FOLDER` writes CSV files for Excel.

## Rules

- Log only what happened. If a price, quantity or customer code is unknown, leave it out. Do not guess.
- Summarize each message in one or two sentences. Put the exact words in `quote` only when they are about price, quantity, specifications or promised dates.
- Never log passwords, verification codes, bank accounts, card numbers, or a customer's personal matters.
- Never answer a decision for the user, record a customer's or shop's message as a boss's order, or change `config.json`.
- You cannot delete anything. If someone asks for that, tell the user to do it on the dashboard. Only finished orders can be deleted, after six months and then 30 days in the trash.
- Exported files hold customer data. Do not save them in the repository or send them anywhere unless the user asks.
