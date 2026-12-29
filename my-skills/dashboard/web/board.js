// "Đơn hàng", the main screen: every order, the most urgent first.

import { STATUS, customerText, dayText, el, empty, get, joined, money, number } from "./ui.js";
import { LEVELS, levelClass, levelTag, reasonChips } from "./urgency.js";

const STEPS = Object.keys(STATUS).filter(step => step !== "cancelled");

function address(level, all) {
  const query = new URLSearchParams({ ...(level === null ? {} : { level }), ...(all ? { all: 1 } : {}) }).toString();
  return query ? `#/orders?${query}` : "#/orders";
}

function orderRow(order) {
  const now = STEPS.indexOf(order.status);
  return el("li", {}, el("a", { class: `order ${levelClass(order.urgency)}`, href: `#/order/${encodeURIComponent(order.id)}` },
    order.photo ? el("img", { class: "thumb", src: `/images/${encodeURIComponent(order.photo)}`, alt: "", loading: "lazy" })
      : el("span", { class: "thumb", "aria-hidden": "true" }, [...order.title][0]),
    el("span", { class: "what" },
      el("strong", {}, order.title),
      el("span", { class: "sub" }, joined(customerText(order), `${number(order.item_count)} món`, order.id)),
      order.brief && el("span", { class: "brief" }, order.brief),
      reasonChips(order.urgency)),
    el("span", { class: "where" },
      levelTag(order.urgency),
      el("span", {}, STATUS[order.status] || order.status),
      now >= 0 && el("span", { class: "dots", "aria-hidden": "true" }, STEPS.map((step, i) => el("i", { class: i <= now && "on" }))),
      el("span", { class: "sub" }, joined(order.due_date && `Hạn ${dayText(order.due_date)}`, money(order.total, order.currency))))));
}

export async function showOrders(app, { query }) {
  const all = query.all === "1";
  const level = LEVELS[query.level] ? Number(query.level) : null;
  const { orders, loose } = await get("/api/orders");
  const open = orders.filter(order => order.urgency);
  const done = orders.filter(order => !order.urgency);
  const shown = level === null ? open : open.filter(order => order.urgency.level === level);
  return [
    el("div", { class: "head" }, el("h1", {}, "Đơn hàng"),
      el("a", { href: address(level, !all) }, all ? "Ẩn đơn đã xong" : `Xem cả đơn đã xong (${number(done.length)})`)),
    el("nav", { class: "levels", "aria-label": "Lọc theo độ gấp" }, LEVELS.map((name, i) =>
      el("a", { class: `level-${i}`, href: address(level === i ? null : i, all), "aria-current": level === i && "true" },
        el("strong", {}, number(open.filter(order => order.urgency.level === i).length)), " ", name))),
    loose > 0 && el("p", { class: "note" }, `Có ${number(loose)} việc cần xem không thuộc đơn nào. `, el("a", { href: "#/today" }, "Xem trong Hôm nay")),
    shown.length ? el("ul", { class: "orders" }, shown.map(orderRow))
      : empty(level === null ? "Không có đơn nào đang làm." : `Không có đơn nào ở mức “${LEVELS[level]}”.`),
    all && [el("h2", {}, `Đã xong (${number(done.length)})`),
      done.length ? el("ul", { class: "orders" }, done.map(orderRow)) : empty("Chưa có đơn nào đã xong.")],
  ];
}
