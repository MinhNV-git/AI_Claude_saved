---
name: order-quote
description: Make the Excel price quote (báo giá) for a customer's order - first from list prices once the customer confirmed the product, then again with the agreed prices once the deals are done. Use when the user or an agent asks to create, redo or update a quote file ("tạo báo giá", "file báo giá", "excel báo giá"). It only makes the file; it does not negotiate, choose prices or send anything.
---

# Order quote

This is a first draft. It does not work out the cost to buy or the profit of an order yet.

Run `scripts/quote.py` from this skill's folder with Python 3.8 or newer (`python3`, or `python` on Windows). It needs the package `XlsxWriter`. If the package is missing, the script says how to install it; ask the user before installing anything.

## Two quotes for each order

| `stage` | When | Price of each item |
|---|---|---|
| `initial` | The customer confirmed exactly which product they want | The shop's list price |
| `final` | The deals with the shop and the customer are done | The unit price the customer agreed to |

- **List price** is the normal price of the exact variant the customer confirmed. Do not count coupons, sale prices, new-customer prices, or lower prices for larger quantities. If the price depends on the quantity, use the one for the smallest quantity. The lower prices are for dealing with the shop later. If the page shows both an old price and a sale price, use the old one. If you cannot tell which is the list price, ask the user.
- `price` of an `offer` in `data-log` may be a sale or quantity price. Check it before using it as the list price.
- For `final`, never use the price agreed with the shop. If you do not have the customer's agreed price, ask the user.
- If the product, variant or quantity changed after a quote, make a new one. Old files are kept.

## What only the user can decide

Never make these up. Ask for all that are missing in one message:

- the exchange rate, if a list price is in CNY
- any markup. The script adds none: at `initial` the customer sees the list price, only converted
- shipping, service fee, tax, and any other fee
- the company's details, how long a quote is valid, and standing notes

The settings are in `~/.tvtask/order-quote.json` (or in `TVTASK_HOME`), outside the repository. The user copies it from `config.example.json` in this skill's folder and fills it in. Do not change it yourself. `exchange_rate` is VND for 1 CNY. What is `null` is left out of the quote. Without a company name, the file can still be made, but tell the user that it has none.

## Make the file

1. If `data-log` is installed, read the order with `context ORDER_ID` for the products, details and quantities. Otherwise take them from the user.
2. Write the input to a temporary file, never on the command line:

```json
{
  "stage": "initial",
  "order_id": "DH-20261223-7A3F1C",
  "customer_name": "Anh Nam",
  "currency": "VND",
  "items": [
    {"product": "Áo khoác nam", "details": "Màu xanh navy, size L", "unit": "cái",
     "quantity": 200, "price": 38.5, "currency": "CNY"}
  ],
  "fees": [],
  "not_included": ["phí vận chuyển", "thuế"],
  "notes": []
}
```

3. Run `python3 scripts/quote.py < FILE`, then delete the temporary file. If the command fails, no quote was made. Fix what the error says; do not work around it.
4. Compare the printed prices, quantities and total with the order.

| Field | Meaning |
|---|---|
| `currency` | Currency of the quote: `VND` (the default) or `CNY` |
| `price`, `currency` of an item | For one unit. At `initial`, a CNY price is changed to VND with the exchange rate. At `final` it must already be in the quote's currency |
| `exchange_rate` | Used instead of the one in the settings, when the user gave another for this order |
| `fees` | Fees to add to the total, in the quote's currency: `{"label": "Phí vận chuyển", "amount": 500000}` |
| `not_included` | Needed every time: what the price does not cover. Give `[]` only if the user said it covers everything |

The answer has `file` (the path), `number`, the unit prices, `total` and the `exchange_rate` used. Files are saved in `~/.tvtask/quotes` as `BaoGia_ORDER_v1.xlsx`, `_v2` and so on.

## After the file is made

- **Do not send it.** The customer gets it only after the user, or an approved `quote` decision, allows this exact file.
- When asking for that approval with `ask` in `data-log`, put `price`, `quantity`, `currency` and `file` in `params`. For an order with several items, use the total as `price` and 1 as `quantity`, and list the items in `context`. Give the exchange rate, what is not included, and at `final` the total of the earlier quote.

## Never in the customer's file

- the shop's name, a product link, the site, or Chinese text from the page
- the price agreed with the shop, the profit, or the price range (min-max) the user gave
- anything about another customer

The script refuses fields it does not know, links, names of shopping sites and Chinese text. It does not check `customer_name` or the user's settings for these. It cannot recognize a shop's name or a private note written in Vietnamese, so check `customer_name`, `product`, `details`, `unit`, `fees`, `not_included` and `notes` yourself.

Do not edit the file by hand, copy it into the repository, or put it anywhere online.
