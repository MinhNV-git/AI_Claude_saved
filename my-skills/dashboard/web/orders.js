// "Khách hàng" and the detail screen of one order.

import {
  FIELD, STATUS, at, confirmBox, customerText, dayText, draft, el, empty, facts, fieldValue, fold, get, joined, keep, money, number,
  orderLink, photos, post, quoted, shopLink, table, tag, time, timeText, webLink,
} from "./ui.js";
import { decisionForm, decisionSummary } from "./decision.js";
import { eventLine } from "./events.js";
import { levelClass, levelTag, reasonChips } from "./urgency.js";

const FINISHED = new Set(["delivered", "cancelled"]);

// ---- customers ----

async function reorder(app, button, item) {
  const yes = await confirmBox({
    title: "Đặt lại món này?", button: "Tạo đơn mới",
    text: `${item.product}\n\nĐơn mới dùng thông số và ảnh cũ, cho cùng khách. AI sẽ hỏi lại giá và tồn kho trước khi báo giá.`,
  });
  if (!yes) return;
  const made = await app.act(button, () => post(at`/api/items/${item.id}/reorder`), "Đã tạo đơn mới.");
  if (made) location.hash = `#/order/${encodeURIComponent(made.order_id)}`;
}

const itemText = item => Object.keys(FIELD).filter(field => !["product", "currency", "link", "note"].includes(field) && field in item)
  .map(field => `${FIELD[field].toLowerCase()} ${fieldValue(field, item[field], item.currency)}`).join(", ");

function search(label, value, go) {
  const input = keep(el("input", { type: "search", autocomplete: "off" }), draft("items"), "text", value);
  return el("form", { class: "row", role: "search", onsubmit: event => { event.preventDefault(); go(input.value.trim()); } },
    el("label", { class: "field" }, label, input), el("button", {}, "Tìm"));
}

export async function showCustomers(app, { query }) {
  const [{ customers, orders }, found] = await Promise.all([
    get("/api/customers"), query.item ? get("/api/items", { text: query.item }) : null]);
  const all = query.all === "1";
  const cards = customers.map(customer => {
    const own = orders.filter(order => order.customer_code === customer.code);
    const shown = all ? own : own.filter(order => !FINISHED.has(order.status));
    if (!all && !shown.length) return null;
    async function remove(event) {
      const button = event.currentTarget;
      const yes = await confirmBox({ title: `Xóa hẳn khách ${customer.code}?`, danger: true, button: "Xóa hẳn", field: { label: `Gõ ${customer.code} để xác nhận`, match: customer.code },
        text: "Tên, nhóm chat và trao đổi của khách này sẽ mất và không lấy lại được." });
      if (yes) app.act(button, () => post(at`/api/customers/${customer.code}/delete`), "Đã xóa khách.");
    }
    return el("section", { class: "card" },
      el("div", { class: "head" }, el("h3", {}, customerText(customer)),
        el("span", { class: "muted" }, customer.last_message_at ? `Trao đổi gần nhất ${timeText(customer.last_message_at)}` : "Chưa có trao đổi")),
      customer.groups.length > 0 && el("p", { class: "muted wrap" }, `Nhóm Zalo: ${customer.groups.join(", ")}`),
      shown.length ? table([
        ["Đơn", order => [orderLink(order.id, order.title), el("div", { class: "muted" }, order.id)]],
        ["Trạng thái", order => STATUS[order.status] || order.status, "nowrap"],
        ["Số món", order => number(order.item_count), "num"],
        ["Tổng tiền", order => money(order.total, order.currency), "num"],
        ["Hạn giao", order => dayText(order.due_date), "nowrap"],
        ["Cập nhật", order => timeText(order.updated_at), "nowrap"],
      ], shown) : el("p", { class: "actions" }, empty("Không còn đơn nào."), el("button", { class: "link", type: "button", onclick: remove }, "Xóa khách này")));
  }).filter(Boolean);
  return [el("div", { class: "head" }, el("h1", {}, "Khách hàng"),
    el("a", { href: all ? "#/customers" : "#/customers?all=1" }, all ? "Chỉ xem đơn đang làm" : "Xem cả đơn đã xong")),
  el("h2", {}, all ? "Tất cả đơn" : "Đơn đang làm"),
  cards.length ? cards : empty(all ? "Chưa có khách nào." : "Không có đơn nào đang làm."),
  el("h2", {}, "Đặt lại món cũ"),
  el("section", { class: "card" }, search("Tên, màu hoặc thông số của món", query.item, text => { location.hash = text ? `#/customers?item=${encodeURIComponent(text)}` : "#/customers"; }),
    found && (found.length ? el("ul", { class: "list" }, found.map(item => el("li", {},
      el("div", { class: "head" }, el("strong", {}, item.product),
        el("button", { type: "button", onclick: event => reorder(app, event.currentTarget, item) }, "Đặt lại")),
      itemText(item), photos(item.images, true), el("div", { class: "muted" }, orderLink(item.order_id), " ", timeText(item.created_at)))))
      : el("p", { class: "muted" }, "Không tìm thấy món nào.")))];
}

// ---- one order ----

function progress(status) {
  if (status === "cancelled") return el("p", { class: "bad" }, "Đơn đã hủy");
  const steps = Object.keys(STATUS).filter(step => step !== "cancelled");
  const now = steps.indexOf(status);
  return el("ol", { class: "steps" }, steps.map((step, i) =>
    el("li", { class: i < now && "past", "aria-current": i === now && "step", title: STATUS[step] }, STATUS[step])));
}

/** The price per piece for the quantity the customer wants. */
function unitPrice(offer, quantity) {
  const tiers = offer.price_tiers.filter(tier => quantity && tier.min_quantity <= quantity);
  return tiers.length ? tiers.reduce((best, tier) => tier.min_quantity > best.min_quantity ? tier : best).price : offer.price;
}

function offersTable(item) {
  if (!item.offers.length) return empty("Chưa có nguồn mua nào.");
  const enough = offer => !item.quantity || offer.min_quantity === null || item.quantity >= offer.min_quantity;
  const lowest = {};
  for (const offer of item.offers.filter(enough)) lowest[offer.currency] = Math.min(lowest[offer.currency] ?? Infinity, unitPrice(offer, item.quantity));
  const several = item.offers.length > 1;
  return table([
    ["Shop", offer => [shopLink(offer.shop_id, offer.shop), el("div", { class: "muted" }, offer.platform)]],
    ["Hàng", offer => [webLink(offer.link, offer.title) || offer.title, el("div", { class: "muted" }, joined(offer.variant, offer.sku && `mã ${offer.sku}`, offer.note)), photos(offer.images, true)]],
    [item.quantity ? `Giá khi mua ${number(item.quantity)}` : "Giá", offer => {
      const price = unitPrice(offer, item.quantity);
      return [money(price, offer.currency), several && enough(offer) && price === lowest[offer.currency] && el("div", { class: "good" }, "Thấp nhất")];
    }, "num"],
    ["Phí ship", offer => money(offer.ship_fee, offer.currency), "num"],
    ["Mua ít nhất", offer => offer.min_quantity === null ? "" : [number(offer.min_quantity), !enough(offer) && el("div", { class: "bad" }, "Chưa đủ")], "num"],
    ["Shop từng làm", offer => {
      const { reply_hours: hours, purchases, late } = offer.shop_profile;
      return [hours !== null && el("div", {}, `Trả lời sau ${number(hours)} giờ`), purchases > 0 && el("div", {}, `Đã mua ${number(purchases)} lần, trễ ${number(late)}`)];
    }],
    ["Ghi lúc", offer => timeText(offer.created_at), "nowrap"],
  ], item.offers);
}

function itemCard(app, item) {
  const versions = item.versions;
  return el("section", { class: "card" },
    el("div", { class: "head" }, el("h3", {}, item.product || "Món đã đánh dấu ghi sai"),
      item.product && el("button", { type: "button", onclick: event => reorder(app, event.currentTarget, item) }, "Đặt lại món này")),
    el("p", { class: "muted" }, item.id),
    facts(Object.keys(FIELD).filter(field => field in item && !["product", "currency"].includes(field)).map(field =>
      [FIELD[field], fieldValue(field, item[field], item.currency)])),
    photos(item.images),
    el("h4", {}, `Khách đổi yêu cầu (${versions.length} phiên bản)`),
    el("ul", { class: "list" }, versions.map(version => el("li", {},
      el("div", { class: "head" }, el("span", { class: version.voided && "voided" }, `${version.version}. `,
        Object.entries(version.changes).filter(([field]) => !(field === "currency" && "target_price" in version.changes)).flatMap(([field, value], i) =>
          [i ? ", " : "", `${(FIELD[field] || field).toLowerCase()}: `, fieldValue(field, value, version.changes.currency)]),
        version.voided && " (ghi sai)"), time(version.created_at)),
      quoted(version.quote), photos(version.images, true)))),
    el("h4", {}, "So sánh nguồn mua"), offersTable(item));
}

function talk(title, messages, who) {
  const recent = messages.slice(-5), older = messages.slice(0, -5);
  const line = message => el("li", {}, el("div", { class: "head" },
    el("strong", {}, message.direction === "in" ? `${who(message)} nhắn` : `Gửi ${who(message).replace(/^Khách$/, "khách")}`), time(message.at)),
  message.summary, quoted(message.quote), photos(message.images, true));
  return el("section", { class: "card" }, el("h3", {}, title),
    older.length > 0 && fold(`talk-${title}`, `Xem ${older.length} lượt trước đó`, el("ul", { class: "list" }, older.map(line))),
    messages.length ? el("ul", { class: "list" }, recent.map(line)) : empty("Chưa có trao đổi nào."));
}

function receiverPart(order) {
  if (!order.receiver) return null;
  const box = el("div");
  const draw = (details, hidden) => box.replaceChildren(facts([["Tên", details.name], ["Điện thoại", details.phone], ["Địa chỉ", details.address]]),
    ...hidden ? [el("button", { class: "link", type: "button", onclick: async () => draw(await get(at`/api/orders/${order.id}/receiver`), false) }, "Hiện đầy đủ")] : []);
  draw(order.receiver, true);
  return [el("h2", {}, "Người nhận"), el("section", { class: "card" }, box)];
}

export async function showOrder(app, { id }) {
  const [order, history] = await Promise.all([get(at`/api/orders/${id}`), get("/api/history", { order_id: id })]);
  const waiting = order.decisions.filter(row => row.status === "waiting");
  const others = order.decisions.filter(row => row.status !== "waiting").reverse();
  const issues = order.issues.filter(issue => !issue.resolved_at);
  const side = party => order.messages.filter(message => message.party === party);
  return [
    order.trashed_at && el("section", { class: "card alert" }, "Đơn này đang ở trong ", el("a", { href: "#/trash" }, "thùng rác"), "."),
    el("p", { class: "back" }, el("a", { href: "#/orders" }, "‹ Tất cả đơn")),
    el("section", { class: `hero ${levelClass(order.urgency)}` },
      el("div", { class: "head" }, el("h1", {}, order.title), levelTag(order.urgency)),
      el("p", { class: "sub" }, order.id),
      el("p", {}, joined(`Khách ${customerText(order)}`, order.total !== null && `Tổng ${money(order.total, order.currency)}`, order.due_date && `Hạn giao ${dayText(order.due_date)}`)),
      reasonChips(order.urgency), progress(order.status)),
    issues.length > 0 && el("section", { class: "card alert" }, el("h3", {}, "Vấn đề chưa xử lý"), el("ul", { class: "list" }, issues.map(issue => el("li", {}, issue.summary)))),
    el("h2", {}, "Tóm tắt"), el("section", { class: "card" }, order.brief ? el("p", { class: "pre wrap" }, order.brief) : empty("AI chưa viết tóm tắt cho đơn này.")),
    waiting.length > 0 && [el("h2", {}, "Chờ bạn quyết định"), waiting.map(row => decisionForm(app, row))],
    el("h2", {}, `Món hàng (${order.items.length})`), order.items.map(item => itemCard(app, item)),
    order.purchases.length > 0 && [el("h2", {}, "Đã đặt mua"), el("section", { class: "card" }, table([
      ["Shop", row => [shopLink(row.shop_id, row.shop), el("div", { class: "muted" }, row.platform)]],
      ["Mã đơn trên web", row => row.site_order_no], ["Số lượng", row => number(row.quantity), "num"],
      ["Giá", row => money(row.price, row.currency), "num"], ["Phí ship", row => money(row.ship_fee, row.currency), "num"],
      ["Mã vận đơn", row => row.tracking_code], ["Hẹn về", row => dayText(row.due_date), "nowrap"],
      ["Đã về", row => row.arrived_date ? dayText(row.arrived_date) : "Chưa", "nowrap"],
    ], order.purchases))],
    el("h2", {}, "Đàm phán"), el("div", { class: "grid" }, talk("Với khách", side("customer"), () => "Khách"), talk("Với shop", side("shop"), message => message.shop)),
    receiverPart(order),
    others.length > 0 && [el("h2", {}, "Quyết định đã có"), others.map(row => el("section", { class: "card" }, decisionSummary(row)))],
    history.events.length > 0 && fold(`history-${id}`, "Toàn bộ lịch sử của đơn", el("section", { class: "card" },
      el("ul", { class: "list" }, history.events.map(event => eventLine(app, event, { withOrder: false }))),
      history.more && el("p", {}, el("a", { href: `#/log?order_id=${encodeURIComponent(id)}` }, "Xem thêm trong Nhật ký")))),
  ];
}
