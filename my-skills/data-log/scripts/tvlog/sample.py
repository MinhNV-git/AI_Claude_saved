"""Fill an empty data folder with made-up records, for tests and previews.

    TVTASK_HOME=/tmp/tvtask-sample python3 -m tvlog.sample
"""

import os
import struct
import tempfile
import zlib
from datetime import date, timedelta
from pathlib import Path

from .base import LogError, stamp, utc_now
from .store import Store

SOURCE = "sample"


def _png(color):
    """A small one-color PNG."""
    def chunk(kind, body):
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))
    rows = (b"\0" + bytes(color) * 64) * 64
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 64, 64, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))


def fill(store):
    if store.one("SELECT 1 FROM customers"):
        raise LogError("this data folder already has data; sample data needs an empty one")

    def add(kind, images=(), **data):
        return store.add(kind, data, SOURCE, images)["id"]

    def ago(**delta):
        return stamp(utc_now() - timedelta(**delta))

    today = date.today()
    with tempfile.TemporaryDirectory() as folder:
        photos = []
        for name, color in (("black", (30, 30, 30)), ("navy", (30, 45, 90)), ("offer", (120, 90, 60))):
            photos.append(Path(folder) / f"{name}.png")
            photos[-1].write_bytes(_png(color))

        jacket = add("order", customer_code="MAU01", customer_name="Khách mẫu 01", group="TrungViet_MAU01_aokhoac",
                     title="Áo khoác nam cho nhân viên", due_date=(today + timedelta(days=20)).isoformat())
        item = add("item", [photos[0]], order_id=jacket, product="Áo khoác nam", color="đen", size="L", quantity=100,
                   target_price=250000, currency="VND", quote="Anh cần 100 áo khoác đen size L")
        add("item_change", [photos[1]], item_id=item, color="xanh navy", quote="Đổi sang xanh navy giúp anh")
        add("item_change", item_id=item, quantity=200, quote="Lấy 200 cái nhé")
        add("item", order_id=jacket, product="Mũ lưỡi trai", color="xanh navy", quantity=200)
        add("customer_message", order_id=jacket, direction="in", summary="Khách đổi màu và tăng lên 200 cái",
            quote="Lấy 200 cái nhé", at=ago(hours=30))
        add("customer_message", order_id=jacket, direction="out", summary="Hẹn báo giá trong ngày", at=ago(hours=29))
        add("customer_message", order_id=jacket, direction="in", summary="Khách hỏi đã có giá chưa", at=ago(hours=3))
        for shop, price, wait in (("Shop mẫu A", 38.5, 2), ("Shop mẫu B", 36, 9)):
            add("offer", [photos[2]], item_id=item, shop=shop, platform="1688", title="男士夹克", price=price,
                currency="CNY", sku=f"JK-{int(price)}", variant="藏青色 L", min_quantity=50,
                price_tiers=[{"min_quantity": 50, "price": price}, {"min_quantity": 200, "price": price - 2}])
            add("shop_message", order_id=jacket, shop=shop, platform="1688", direction="out",
                summary="Hỏi giá 200 cái, tồn kho và thời gian giao", at=ago(hours=60))
            add("shop_message", order_id=jacket, shop=shop, platform="1688", direction="in",
                summary="Còn hàng, 3 ngày xuất kho", quote="有货，3天发货", at=ago(hours=60 - wait))
        add("shop_message", order_id=jacket, shop="Shop mẫu B", platform="1688", direction="out",
            summary="Hỏi thêm ảnh thật", at=ago(hours=26))
        add("status", order_id=jacket, status="sourcing")
        add("brief", order_id=jacket, text="Khách cần 200 áo khoác navy size L và 200 mũ.\nShop B rẻ nhất: 34 CNY từ 200"
            " cái, giao 3 ngày.\nĐang chờ: bạn duyệt giá deal; khách đang hỏi giá.")
        store.ask("deal", "Deal giá với Shop mẫu B cho 200 áo khoác?", [
            {"label": "Deal xuống 32 CNY", "params": {"target_price": 32, "limit_price": 34}},
            {"label": "Deal xuống 30 CNY", "params": {"target_price": 30, "limit_price": 34}},
        ], SOURCE, item_id=item, recommended=0, params={"shop": "Shop mẫu B", "quantity": 200, "currency": "CNY"},
            context="Shop A 36,5 CNY, Shop B 34 CNY cho 200 cái.", hours=48)
        store.ask("reply", "Khách phàn nàn chờ lâu, trả lời thế nào?", [
            {"label": "Xin lỗi, hẹn chiều nay", "params": {"text": "Em xin lỗi anh, chiều nay em gửi báo giá ạ."}},
        ], SOURCE, order_id=jacket, params={"to": "TrungViet_MAU01_aokhoac"})

        lamp = add("order", customer_code="MAU02", customer_name="Khách mẫu 02", title="Đèn bàn LED")
        lamp_item = add("item", order_id=lamp, product="Đèn bàn LED", color="trắng", quantity=50)
        add("status", order_id=lamp, status="ordered", total=12500000, currency="VND")
        add("receiver", order_id=lamp, name="Người nhận mẫu", phone="0900000123", address="Địa chỉ mẫu")
        add("purchase", order_id=lamp, item_id=lamp_item, shop="Shop mẫu A", platform="1688", price=45, quantity=50,
            currency="CNY", site_order_no="MAU-0001", tracking_code="VD-MAU-1",
            due_date=(today - timedelta(days=2)).isoformat())
        add("issue", order_id=lamp, summary="Khách hỏi về thanh toán, cần bạn trả lời")

        done = add("order", customer_code="MAU02", title="Bình giữ nhiệt")
        done_item = add("item", order_id=done, product="Bình giữ nhiệt 1 lít", quantity=30)
        bought = add("purchase", order_id=done, item_id=done_item, shop="Shop mẫu B", platform="1688", price=22,
                     quantity=30, currency="CNY", due_date=today.isoformat())
        add("purchase_change", purchase_id=bought, arrived_date=today.isoformat())
        add("status", order_id=done, status="delivered", total=3600000, currency="VND")

        old = add("order", customer_code="MAU03", customer_name="Khách mẫu 03", title="Ghế văn phòng (đơn cũ)")
        add("item", order_id=old, product="Ghế văn phòng", quantity=10)
        add("status", order_id=old, status="cancelled")
        with store.transaction():
            store.run("UPDATE orders SET trashed_at = ? WHERE id = ?", ago(days=31), old)


if __name__ == "__main__":
    if "TVTASK_HOME" not in os.environ:
        raise SystemExit("set TVTASK_HOME to an empty folder first, so your real data is left alone")
    with Store() as sample_store:
        fill(sample_store)
        print(sample_store.folder)
