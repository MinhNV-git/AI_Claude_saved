#!/usr/bin/env python3
"""Make a customer's price quote as an Excel file.

    python3 quote.py < quote.json

Prints the path, unit prices and total as JSON. The file holds only what the
customer may see: a field this script does not know is refused, not ignored.
"""

import json
import os
import re
import sys
import unicodedata
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

TITLES = {"initial": "BÁO GIÁ", "final": "BÁO GIÁ CHÍNH THỨC"}
DECIMALS = {"VND": 0, "CNY": 2}
NUMBER_FORMAT = {"VND": "#,##0", "CNY": "#,##0.00"}

QUOTE_FIELDS = {"stage", "order_id", "customer_name", "currency", "exchange_rate", "items", "fees", "not_included",
                "notes"}
ITEM_FIELDS = {"product", "details", "unit", "quantity", "price", "currency"}
FEE_FIELDS = {"label", "amount"}
CONFIG_FIELDS = {"company", "exchange_rate", "valid_days", "notes"}
COMPANY_FIELDS = {"name", "address", "phone", "email", "tax_code"}

# Signs that text was copied from a shop's page.
LINK = re.compile(r"https?:|www\.|\b[\w-]+\.(?:com|cn|vn|net|shop)\b", re.IGNORECASE)
SITE = re.compile(r"taobao|tmall|alibaba|aliexpress|pinduoduo|weidian|(?<!\d)1688(?!\d)", re.IGNORECASE)
CHINESE = re.compile(r"[\u3400-\u9fff]")


class QuoteError(Exception):
    """A problem the caller can fix. The message says how."""


def check_fields(where, data, allowed):
    if not isinstance(data, dict):
        raise QuoteError(f"{where} must be a JSON object")
    unknown = sorted(set(data) - allowed)
    if unknown:
        raise QuoteError(f"{where} has fields that do not belong in a quote: {', '.join(unknown)}")


def read_text(where, value, required=False, from_shop=True):
    """Text the customer will read. `from_shop` is for text that may be copied from a shop's page."""
    if value is None or value == "":
        if required:
            raise QuoteError(f"{where} is missing")
        return ""
    if not isinstance(value, str):
        raise QuoteError(f"{where} must be text")
    if not from_shop:
        return value.strip()
    # Full-width letters and digits count as the normal ones.
    folded = unicodedata.normalize("NFKC", value)
    if LINK.search(folded) or SITE.search(folded):
        raise QuoteError(f"{where} holds a link or a shopping site, which a customer must not see: {value!r}")
    if CHINESE.search(folded):
        raise QuoteError(f"{where} holds Chinese text, which points to the shop. Write it in Vietnamese: {value!r}")
    return value.strip()


def read_texts(where, values, from_shop=True):
    if not isinstance(values, list):
        raise QuoteError(f"{where} must be a list of texts")
    return [read_text(where, value, required=True, from_shop=from_shop) for value in values]


def read_number(where, value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 < value < float("inf"):
        raise QuoteError(f"{where} must be a number above 0, without quotes or separators; got {value!r}")
    return Decimal(str(value))


def read_currency(where, value):
    if value not in DECIMALS:
        raise QuoteError(f"{where} must be one of: {', '.join(DECIMALS)}; got {value!r}")
    return value


def rounded(amount, currency):
    if amount >= 10 ** 15:  # Excel keeps 15 digits
        raise QuoteError(f"an amount is too large for a quote: {amount:.3E}")
    return amount.quantize(Decimal(1).scaleb(-DECIMALS[currency]), rounding=ROUND_HALF_UP)


def plain(number):
    return int(number) if number == number.to_integral_value() else float(number)


def data_folder():
    custom = os.environ.get("TVTASK_HOME")
    return Path(custom).expanduser() if custom else Path.home() / ".tvtask"


def load_config(folder):
    path = folder / "order-quote.json"
    if not path.exists():
        return {}
    try:
        config = json.loads(path.read_text(encoding="utf-8-sig"))
    except ValueError as error:
        raise QuoteError(f"{path} is not valid JSON: {error}") from error
    check_fields(str(path), config, CONFIG_FIELDS)
    check_fields(f"company in {path}", config.get("company") or {}, COMPANY_FIELDS)
    return config


def build(data, config):
    """Check the input and work out every price in the quote's currency."""
    check_fields("the quote", data, QUOTE_FIELDS)
    stage = data.get("stage")
    if stage not in TITLES:
        raise QuoteError(f"stage must be one of: {', '.join(TITLES)}")
    order_id = data.get("order_id")
    if not isinstance(order_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", order_id):
        raise QuoteError("order_id must hold only letters, digits, - and _")
    currency = read_currency("currency", data.get("currency", "VND"))
    if not isinstance(data.get("items"), list) or not data["items"]:
        raise QuoteError("items must list at least one product")
    if "not_included" not in data:
        raise QuoteError("not_included is missing: list what the price does not cover, or give [] if it covers all")

    rate = None
    items = []
    for position, item in enumerate(data["items"], 1):
        where = f"item {position}"
        check_fields(where, item, ITEM_FIELDS)
        price = read_number(f"price of {where}", item.get("price"))
        given = read_currency(f"currency of {where}", item.get("currency"))
        if given != currency:
            if stage == "final":
                raise QuoteError(f"{where} is in {given}, but the quote is in {currency}. A final quote needs the "
                                 "price the customer agreed to, in the quote's currency")
            if (given, currency) != ("CNY", "VND"):
                raise QuoteError(f"{where} cannot be changed from {given} to {currency}")
            if rate is None:
                rate = data.get("exchange_rate", config.get("exchange_rate"))
                if rate is None:
                    raise QuoteError("exchange_rate is missing: ask the user how many VND to count for 1 CNY")
                rate = read_number("exchange_rate", rate)
            price *= rate
        price = rounded(price, currency)
        if price == 0:
            raise QuoteError(f"price of {where} is 0 after rounding")
        quantity = read_number(f"quantity of {where}", item.get("quantity"))
        items.append({
            "product": read_text(f"product of {where}", item.get("product"), required=True),
            "details": read_text(f"details of {where}", item.get("details")),
            "unit": read_text(f"unit of {where}", item.get("unit")) or "cái",
            "quantity": quantity, "price": price, "amount": rounded(price * quantity, currency),
        })

    if not isinstance(data.get("fees", []), list):
        raise QuoteError("fees must be a list")
    fees = []
    for position, fee in enumerate(data.get("fees", []), 1):
        check_fields(f"fee {position}", fee, FEE_FIELDS)
        fees.append({"label": read_text(f"label of fee {position}", fee.get("label"), required=True),
                     "amount": rounded(read_number(f"amount of fee {position}", fee.get("amount")), currency)})

    today = date.today()
    valid_days = config.get("valid_days")
    if valid_days is not None and (isinstance(valid_days, bool) or not isinstance(valid_days, int) or valid_days < 1):
        raise QuoteError("valid_days in the settings must be a whole number of days")
    return {
        "stage": stage, "order_id": order_id, "currency": currency, "rate": rate, "items": items, "fees": fees,
        "customer_name": read_text("customer_name", data.get("customer_name"), from_shop=False),
        "not_included": read_texts("not_included", data["not_included"]),
        "notes": read_texts("notes", data.get("notes", []))
        + read_texts("notes in the settings", config.get("notes") or [], from_shop=False),
        "company": {field: read_text(f"company {field} in the settings", value, from_shop=False)
                    for field, value in (config.get("company") or {}).items()},
        "date": today,
        "valid_until": today + timedelta(days=valid_days) if valid_days else None,
        "total": sum((line["amount"] for line in items + fees), Decimal(0)),
    }


def next_file(folder, order_id):
    """The first free version, so a quote that was already sent is never replaced."""
    version = 1
    while (path := folder / f"BaoGia_{order_id}_v{version}.xlsx").exists():
        version += 1
    return path, f"BG-{order_id}-{version}"


def write(quote, number, path):
    try:
        import xlsxwriter
    except ImportError:
        raise QuoteError("the Python package XlsxWriter is not installed. Ask the user to install it: "
                         "`sudo apt install python3-xlsxwriter` on Debian or Ubuntu, "
                         "`python3 -m pip install --user XlsxWriter` elsewhere") from None

    book = xlsxwriter.Workbook(str(path), {"strings_to_formulas": False, "strings_to_urls": False})
    sheet = book.add_worksheet("Báo giá")
    money = NUMBER_FORMAT[quote["currency"]]

    def style(**extra):
        return book.add_format({"font_name": "Arial", "font_size": 10, "valign": "vcenter", **extra})

    text, bold = style(text_wrap=True), style(bold=True, text_wrap=True)
    cell = style(border=1, text_wrap=True)
    center = style(border=1, align="center")
    amount = style(border=1, num_format=money)
    header = style(border=1, bold=True, align="center", text_wrap=True, bg_color="#D9E2F3")
    label = style(border=1, bold=True, align="right")
    total = style(border=1, bold=True, num_format=money, bg_color="#FFF2CC")
    total_label = style(border=1, bold=True, align="right", bg_color="#FFF2CC")

    for column, width in enumerate((5, 30, 34, 8, 10, 15, 18)):
        sheet.set_column(column, column, width)
    last = 6
    row = 0

    def line(value, form):
        nonlocal row
        sheet.merge_range(row, 0, row, last, "", form)
        sheet.write_string(row, 0, value, form)
        # Excel does not grow a merged row by itself.
        sheet.set_row(row, max(form.font_size * 1.6, 15 * sum(-(-len(part) // 105) or 1 for part in value.split("\n"))))
        row += 1

    company = quote["company"]
    if company.get("name"):
        line(company["name"], style(bold=True, font_size=13))
    for field, name in (("address", "Địa chỉ"), ("phone", "Điện thoại"), ("email", "Email"), ("tax_code", "Mã số thuế")):
        if company.get(field):
            line(f"{name}: {company[field]}", text)
    if row:
        row += 1
    line(TITLES[quote["stage"]], style(bold=True, font_size=16, align="center"))
    line(f"Số: {number}", style(align="center"))
    row += 1
    if quote["customer_name"]:
        line(f"Khách hàng: {quote['customer_name']}", bold)
    line(f"Ngày báo giá: {quote['date']:%d/%m/%Y}", text)
    if quote["valid_until"]:
        line(f"Hiệu lực đến: {quote['valid_until']:%d/%m/%Y}", text)
    line(f"Đơn vị tiền: {quote['currency']}", text)
    row += 1

    names = ("STT", "Sản phẩm", "Quy cách", "ĐVT", "Số lượng", "Đơn giá", "Thành tiền")
    for column, name in enumerate(names):
        sheet.write_string(row, column, name, header)
    sheet.set_row(row, 22)
    sheet.repeat_rows(row)
    row += 1

    # Formulas carry their result, because previews in chat apps do not calculate.
    digits = DECIMALS[quote["currency"]]
    first = row
    for position, item in enumerate(quote["items"], 1):
        sheet.write_number(row, 0, position, center)
        sheet.write_string(row, 1, item["product"], cell)
        sheet.write_string(row, 2, item["details"], cell)
        sheet.write_string(row, 3, item["unit"], center)
        sheet.write_number(row, 4, item["quantity"], style(border=1, num_format="#,##0.##" if item["quantity"] % 1
                                                         else "#,##0"))
        sheet.write_number(row, 5, item["price"], amount)
        sheet.write_formula(row, 6, f"=ROUND(E{row + 1}*F{row + 1},{digits})", amount, plain(item["amount"]))
        row += 1
    for fee in quote["fees"]:
        sheet.merge_range(row, 0, row, last - 1, "", label)
        sheet.write_string(row, 0, fee["label"], label)
        sheet.write_number(row, last, fee["amount"], amount)
        row += 1
    sheet.merge_range(row, 0, row, last - 1, "", total_label)
    sheet.write_string(row, 0, "TỔNG CỘNG", total_label)
    sheet.write_formula(row, last, f"=SUM(G{first + 1}:G{row})", total, plain(quote["total"]))
    sheet.set_row(row, 20)
    row += 2

    if quote["not_included"]:
        line("Giá trên chưa bao gồm: " + "; ".join(quote["not_included"]) + ".", bold)
    for note in quote["notes"]:
        line(f"- {note}", text)

    sheet.hide_gridlines(2)
    sheet.set_paper(9)
    sheet.set_landscape()
    sheet.fit_to_pages(1, 0)
    book.close()


def main():
    # An error may quote Vietnamese text, which a Windows code page can garble.
    sys.stderr.reconfigure(encoding="utf-8", errors="backslashreplace")
    try:
        if len(sys.argv) > 1:
            raise QuoteError("give the quote as JSON on standard input: python3 quote.py < quote.json")
        try:
            data = json.loads(sys.stdin.buffer.read().decode("utf-8-sig"))
        except ValueError as error:
            raise QuoteError(f"the input is not valid JSON: {error}") from error
        quote = build(data, load_config(data_folder()))
        folder = data_folder() / "quotes"
        folder.mkdir(parents=True, exist_ok=True)
        path, number = next_file(folder, quote["order_id"])
        write(quote, number, path)
    except (QuoteError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    result = {
        "file": str(path), "number": number, "stage": quote["stage"], "currency": quote["currency"],
        "items": [{"product": item["product"], "quantity": plain(item["quantity"]), "price": plain(item["price"]),
                   "amount": plain(item["amount"])} for item in quote["items"]],
        "fees": [{"label": fee["label"], "amount": plain(fee["amount"])} for fee in quote["fees"]],
        "total": plain(quote["total"]), "not_included": quote["not_included"],
        "exchange_rate": plain(quote["rate"]) if quote["rate"] else None,
        "company_name_missing": not quote["company"].get("name"),
    }
    # ASCII output survives any Windows console code page.
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
