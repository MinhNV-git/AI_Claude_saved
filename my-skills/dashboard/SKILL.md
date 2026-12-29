---
name: dashboard
description: Open the TVTask dashboard, a local web page where the user follows customers, orders and shops, answers the AI's decisions, pauses the AI, and restores or deletes old orders. Use when the user asks to see or open the dashboard, or to answer decisions, delete orders or export the log.
---

# Dashboard

A web page on the user's own computer. It shows what the `data-log` skill has recorded and writes the user's answers back to it. The `data-log` skill must be installed next to this one.

Run `scripts/dashboard.py` from this skill's folder with Python 3.8 or newer (`python3`, or `python` on Windows). It needs no other packages.

```bash
python3 scripts/dashboard.py            # open the dashboard
python3 scripts/dashboard.py --sample   # try it with made-up data; real data is left alone
```

- The command keeps running while the dashboard is in use, so run it in the background. Stopping it closes the dashboard.
- It opens the page in the default browser and prints the address. `--no-open` only prints it.
- If it says that the port is in use, the dashboard is probably already running. Tell the user to go to `http://127.0.0.1:8765/` in the browser it was opened in.
- The page refreshes by itself when a skill or agent logs something.

## Screens

| Screen | What it holds |
|---|---|
| Đơn hàng | The main screen: every order, the most urgent first, colored by urgency. Clicking one opens it |
| Hôm nay | Issues the AI reported, decisions to answer, a boss's order that overruled the user, reminders, the report of any day |
| Khách hàng | Each customer's orders; find an item bought before and order it again |
| An order | Progress, brief, items with every version and image, offers side by side, purchases, negotiations, receiver, history |
| Shop | Reply time, late deliveries, prices and past purchases |
| Nhật ký | Search and filter the log, mark a record as wrong, export to CSV, the trash |

While decisions or issues wait for the user, every other screen shows a banner, and the browser tab shows their number.

## Urgency

An open order takes the highest level that applies, and shows the reasons:

| Level | When |
|---|---|
| Rất gấp | Past its due date, due today or tomorrow, or the customer has waited too long for an answer |
| Gấp | The AI could not do approved work, a boss overruled the user and that order is not carried out yet, a decision waits for the user, an issue is open, goods from a shop are late, or it is due within 3 days |
| Cần để ý | A shop has not answered for too long, or it is due within 7 days |
| Bình thường | None of these |

Failed work counts for 7 days, or until it is taken up again: a later decision of the same kind for the same order and item, or a purchase if an order with a shop failed. So after a failure, `ask` again or log the new `purchase`.

"Too long" is what the user set under "Đổi mốc nhắc" on "Hôm nay".

## Notices

A skill that is stopped by something only the user can solve creates a decision of kind `other` with `notice` in its `params` (see "Asking the user" in `data-log`). The dashboard names the card after it and shows the other params as facts that cannot be edited:

| `notice` | Meaning | Other params |
|---|---|---|
| `login_required` | A site needs the user to sign in | `site`, `link` |
| `security_check` | A site shows a CAPTCHA or security check | `site`, `link` |
| `voltage` | An electrical product may not fit the customer's voltage | `found`, `needed` |

`link` is optional: the http or https address of the page where the AI is stuck, without any login token. Anything else is not shown.

An answer does not wake an AI that has stopped. The dashboard tells the user to ask Claude to continue; then look at `decisions --status approved`.

Each option carries an `action` in its `params` for the skill that asked. The user sees only the option's label. If the notice belongs to no order, say in `context` what it is for.

## Rules

- The dashboard is for the user. Never open its address yourself, press its buttons, call its server, or import its code to answer a decision, delete an order or resume the AI. To read the data, use the `data-log` skill.
- The printed address holds the key to the page. Give it only to the user.
- Never fall back to `--sample` when the user asked for the real dashboard. If the command fails, tell the user what it says.
