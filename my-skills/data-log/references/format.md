# Data format (version 3)

## Data folder

`~/.tvtask`, or `TVTASK_HOME` if it is set. It holds customer data, so never commit it.

| File | What it is |
|---|---|
| `tvtask.db` | SQLite database with all records |
| `images/` | Images, each stored once under its SHA-256 |
| `backups/` | Copies of the database, one a day, the last seven. Images are not included |
| `config.json` | Bosses and settings. Copy it from `config.example.json` |

## Fields for `add`

| Type | Required | Optional |
|---|---|---|
| `customer` | `customer_code` | `customer_name`, `group` |
| `order` | `customer_code`, `title` | `customer_name`, `group`, `due_date` |
| `item` | `order_id`, `product` | `quantity`, `color`, `size`, `material`, `target_price`, `currency`, `link`, `specs`, `note`, `quote` |
| `item_change` | `item_id` | the same as `item`, and `product`. An empty value removes a detail |
| `offer` | `item_id`, `shop`, `platform`, `title`, `price` | `currency`, `link`, `sku`, `variant`, `price_tiers`, `min_quantity`, `ship_fee`, `shop_link`, `note` |
| `purchase` | `order_id`, `shop`, `platform`, `price`, `quantity` | `item_id`, `currency`, `site_order_no`, `ship_fee`, `tracking_code`, `due_date`, `shop_link`, `note` |
| `purchase_change` | `purchase_id` | `site_order_no`, `ship_fee`, `tracking_code`, `due_date`, `arrived_date`, `note`. An empty value removes a detail |
| `customer_message` | `direction`, `summary` | `order_id` or `customer_code` (one is needed), `group`, `quote`, `at` |
| `shop_message` | `shop`, `platform`, `direction`, `summary` | `order_id`, `quote`, `at`, `shop_link` |
| `status` | `order_id`, `status` | `total`, `currency`, `due_date`, `note` |
| `receiver` | `order_id`, `name`, `phone`, `address` | |
| `brief` | `order_id`, `text` (up to 2000 characters) | |
| `issue` | `summary` | `order_id` |
| `issue_resolved` | `issue_id`, `resolution` | |

- `currency` is `CNY` or `VND`, and is needed with every `price`, `target_price` or `total`. Shipping fees are in the same currency.
- `price` is for one item. `sku` is the shop's product code, `site_order_no` the order number on the shop's site.
- `specs` is a JSON object, such as `{"power": "50 W"}`. `price_tiers` is a JSON list, such as `[{"min_quantity": 100, "price": 35}]`.
- `direction` is `in` (received) or `out` (sent). `at` is when a message was sent, if that was not just now.
- Dates look like `2026-12-23`, times like `2026-12-23T14:30`, in this computer's time zone. Stored times are in UTC.
- `due_date` of an order is when the customer needs it. Of a purchase, it is when the goods should reach the warehouse.
- Order ids look like `DH-20261223-7A3F1C`, item ids like `DH-20261223-7A3F1C-01`.

## Order status

| `status` | Meaning |
|---|---|
| `requested` | The customer asked. Every order starts here |
| `sourcing` | Looking for products, or a quote is waiting for approval |
| `quoted` | The approved quote was sent to the customer |
| `confirmed` | The customer agreed; ready to place with the shop |
| `ordered` | Placed with the shop |
| `shipping` | On the way |
| `delivered` | The customer received it |
| `cancelled` | Stopped at any stage |

`delivered` and `cancelled` finish an order. Decisions still open for it expire.

## Decisions

Before the work can start, `params` must hold:

| `kind` | Needed |
|---|---|
| `quote` | `price`, `currency`, `quantity` (and `min_price`, the lowest price the customer may get, if there is room to deal; `file`, the path of the quote file, if one is to be sent) |
| `deal` | `shop`, `quantity`, `target_price`, `currency` (and `limit_price`, if there is a limit) |
| `order` | `shop`, `variant`, `quantity`, `price`, `currency` |
| `reply` | `to`, `text` |
| `cancel`, `other` | nothing |

A price, quantity or currency cannot be changed while approving a decision that has a `file`, because the file already holds them. The user rejects it with a note instead.

| `status` | Meaning |
|---|---|
| `waiting` | Waiting for the user |
| `approved` | May be carried out |
| `running` | Someone is carrying it out |
| `done`, `failed` | Carried out, see `result` |
| `rejected` | The user said no |
| `expired` | Too late, or the order was finished |
| `replaced` | A boss decided otherwise, see `replaced_by` |

## `config.json`

- `admins`: the bosses. `priority` 1 is the highest, and each boss has a different one. `chats` are the exact names of the Zalo chats where they may give orders. `can` holds any of `quote`, `deal`, `order`, `reply`, `cancel`. `phone` is for checking the account.
- `admin_message_max_age_hours`: a boss's message is followed for this long after it was sent, and expires if it was not started by then. A decision by a higher boss also blocks a lower one for this long.
- `customer_group_pattern`: a regular expression that finds the customer code in a group name. Change it if the company name in the `zalo-web` group format changes.
- `reminders`: after how many hours a waiting customer or shop is shown.

## Keeping and deleting

A finished order is kept for six months, then moves to the trash by itself. After 30 days there, the user can delete it for good on the dashboard. That removes its images and database backups too. Restoring an order keeps it for another six months. Shops keep their prices and timing, without anything about the customer.

## For programs

`scripts/tvlog` is the only code that should touch the data. Open one `Store()` per thread or web request:

```python
from tvlog import LogError, Store

with Store() as store:
    store.context(order_id)
```

To try things with made-up data, run `TVTASK_HOME=/tmp/tvtask-sample python3 -m tvlog.sample` from `scripts`.
