// "Shop": how each shop has performed, and what was bought there.

import { at, dayText, el, empty, get, joined, money, number, orderLink, shopLink, table, timeText, webLink } from "./ui.js";

const replyTime = shop => shop.reply_hours === null ? "Chưa rõ" : `${number(shop.reply_hours)} giờ`;

export async function showShops() {
  const shops = await get("/api/shops");
  return [el("h1", {}, "Shop"), el("h2", {}, `Hồ sơ shop (${shops.length})`),
    shops.length ? el("section", { class: "card" }, table([
      ["Shop", shop => shopLink(shop.id, shop.name)], ["Web", shop => shop.platform],
      ["Thời gian trả lời", replyTime, "num"], ["Số lần mua", shop => number(shop.purchases), "num"],
      ["Giao trễ", shop => number(shop.late), "num"],
    ], shops)) : empty("Chưa có shop nào trong log.")];
}

export async function showShop(app, { id }) {
  const shop = await get(at`/api/shops/${id}`);
  // An order that was deleted for good leaves its prices here, without the link.
  const from = row => row.item_id || row.order_id ? orderLink(row.order_id || row.item_id.replace(/-\d+$/, "")) : "";
  return [el("p", {}, el("a", { href: "#/shops" }, "Tất cả shop")), el("h1", {}, shop.name),
    el("p", {}, shop.platform, shop.link && [" · ", webLink(shop.link, "Mở trang shop")]),
    el("p", {}, joined(`Trả lời trung bình: ${replyTime(shop).toLowerCase()}`, `đã mua ${number(shop.purchases)} lần`, `giao trễ ${number(shop.late)} lần`)),
    shop.note && el("p", { class: "pre wrap" }, shop.note),
    el("h2", {}, "Đã mua"), el("section", { class: "card" }, shop.bought.length ? table([
      ["Đơn", from], ["Giá chốt", row => money(row.price, row.currency), "num"], ["Số lượng", row => number(row.quantity), "num"],
      ["Hẹn về", row => dayText(row.due_date), "nowrap"], ["Đã về", row => row.arrived_date ? dayText(row.arrived_date) : "Chưa", "nowrap"],
      ["Ngày đặt", row => timeText(row.created_at), "nowrap"],
    ], shop.bought) : empty("Chưa mua lần nào.")),
    el("h2", {}, "Hàng đã xem"), el("section", { class: "card" }, shop.offers.length ? table([
      ["Hàng", row => [webLink(row.link, row.title) || row.title, el("div", { class: "muted" }, joined(row.variant, row.sku && `mã ${row.sku}`))]],
      ["Giá", row => money(row.price, row.currency), "num"],
      ["Giá theo số lượng", row => row.price_tiers.map(tier => el("div", {}, `từ ${number(tier.min_quantity)}: ${money(tier.price, row.currency)}`))],
      ["Đơn", from], ["Ghi lúc", row => timeText(row.created_at), "nowrap"],
    ], shop.offers) : empty("Chưa có hàng nào."))];
}
