// Building blocks shared by the screens. Text from customers and shops only ever
// goes in as text nodes, never as HTML.

export const $ = id => document.getElementById(id);

export function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (value === undefined || value === null || value === false) continue;
    if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
    else node.setAttribute(key, value === true ? "" : value);
  }
  node.append(...children.flat(Infinity).filter(child => child || child === 0));
  return node;
}

// ---- words ----

export const STATUS = {
  requested: "Mới yêu cầu", sourcing: "Đang tìm hàng", quoted: "Đã báo giá", confirmed: "Khách đã chốt",
  ordered: "Đã đặt hàng", shipping: "Đang giao", delivered: "Đã giao", cancelled: "Đã hủy",
};
export const KIND = {
  quote: "Báo giá cho khách", deal: "Deal giá với shop", order: "Tạo đơn trên web mua",
  reply: "Trả lời tin nhắn", cancel: "Hủy đơn", other: "Việc khác",
};
export const DECISION = {
  waiting: "Chờ bạn", approved: "Đã duyệt, chờ AI làm", running: "AI đang làm", done: "Đã làm xong",
  failed: "Làm không được", rejected: "Bạn từ chối", expired: "Hết hạn", replaced: "Sếp quyết định khác",
};
export const FIELD = {
  product: "Món", quantity: "Số lượng", color: "Màu", size: "Kích thước", material: "Chất liệu",
  target_price: "Giá mong muốn", currency: "Tiền tệ", link: "Link", specs: "Thông số", note: "Ghi chú",
};
export const EVENT = {
  customer: "Khách", order: "Đơn mới", item: "Món mới", item_change: "Đổi yêu cầu", offer: "Nguồn mua",
  purchase: "Đặt hàng", purchase_change: "Cập nhật đơn mua", customer_message: "Chat khách", shop_message: "Chat shop",
  status: "Trạng thái", receiver: "Người nhận", brief: "Tóm tắt", issue: "Vấn đề", issue_resolved: "Đã xử lý",
  decision: "Phiếu hỏi", decision_answer: "Quyết định", decision_start: "Bắt đầu làm", decision_result: "Kết quả",
  admin_order: "Lệnh của sếp", paused: "Tạm dừng AI", resumed: "AI chạy tiếp", reorder: "Đặt lại",
  void: "Đánh dấu ghi sai", trashed: "Vào thùng rác", restored: "Khôi phục",
};
// The only records the store lets the user mark as wrong.
export const VOIDABLE = new Set([
  "item", "item_change", "offer", "purchase", "purchase_change", "customer_message", "shop_message", "issue", "status"]);

export const joined = (...parts) => parts.filter(part => part || part === 0).join(" · ");
export const number = value => Number(value).toLocaleString("vi-VN", { maximumFractionDigits: 2 });
export const money = (value, currency) => value === null || value === undefined ? ""
  : `${number(value)} ${currency === "VND" ? "đ" : currency || "(chưa rõ tiền tệ)"}`;

const two = value => String(value).padStart(2, "0");
export const isoDay = date => `${date.getFullYear()}-${two(date.getMonth() + 1)}-${two(date.getDate())}`;
/** A calendar date such as 2026-12-23, which has no time zone. */
export function dayText(text) {
  if (!text) return "";
  const [year, month, day] = text.split("-");
  return Number(year) === new Date().getFullYear() ? `${day}/${month}` : `${day}/${month}/${year}`;
}
export function timeText(text) {
  if (!text) return "";
  const date = new Date(text);
  return `${two(date.getHours())}:${two(date.getMinutes())} ${dayText(isoDay(date))}`;
}
export const time = text => el("span", { class: "muted nowrap" }, timeText(text));
export const customerText = row => joined(row.customer_code || row.code, row.customer_name || row.name);

// ---- pieces ----

export const orderLink = (id, text) => el("a", { href: `#/order/${encodeURIComponent(id)}` }, text || id);
export const shopLink = (id, text) => el("a", { href: `#/shop/${encodeURIComponent(id)}` }, text);
export const tag = text => el("span", { class: "tag" }, text);
export const empty = text => el("p", { class: "muted" }, text);
export const quoted = text => text && el("blockquote", {}, `“${text}”`);

export function webLink(address, text = "Mở link") {
  if (!/^https?:\/\//i.test(address || "")) return address || "";
  return el("a", { href: address, target: "_blank", rel: "noopener noreferrer" }, text);
}

export function photos(names, small) {
  if (!names?.length) return null;
  return el("div", { class: small ? "photos small" : "photos" }, names.map((name, i) => {
    const address = `/images/${encodeURIComponent(name)}`;
    return el("a", { href: address, target: "_blank", rel: "noopener" },
      el("img", { src: address, alt: `Ảnh ${i + 1}`, loading: "lazy" }));
  }));
}

/** Rows of [label, value]; rows without a value are left out. */
export function facts(rows) {
  const shown = rows.filter(([, value]) => value || value === 0);
  return shown.length > 0 && el("dl", { class: "facts" }, shown.map(([label, value]) => [el("dt", {}, label), el("dd", {}, value)]));
}

/** Columns are [title, row => value, class]. */
export function table(columns, rows) {
  return el("div", { class: "scroll" }, el("table", {},
    el("thead", {}, el("tr", {}, columns.map(([title, , kind]) => el("th", { scope: "col", class: kind }, title)))),
    el("tbody", {}, rows.map(row => el("tr", {}, columns.map(([, value, kind]) => el("td", { class: kind }, value(row) ?? "")))))));
}

const opened = new Set();
/** A <details> that stays open when the screen is drawn again. */
export function fold(key, title, ...children) {
  return el("details", { open: opened.has(key), ontoggle: event => { event.target.open ? opened.add(key) : opened.delete(key); } },
    el("summary", {}, title), el("div", {}, children));
}

export function fieldValue(field, value, currency) {
  if (value === null) return "bỏ";
  if (field === "target_price") return money(value, currency);
  if (field === "link") return webLink(value);
  if (typeof value === "number") return number(value);
  if (typeof value === "object") return Object.entries(value).map(([key, part]) => `${key}: ${typeof part === "object" ? JSON.stringify(part) : part}`).join(", ");
  return value;
}

// ---- what the user is typing ----

const drafts = new Map();
/** What was typed under this key, as an object to change. It outlives a redraw. */
export function draft(key) {
  if (!drafts.has(key)) drafts.set(key, {});
  return drafts.get(key);
}
export const forget = key => drafts.delete(key);
/** Only answers to decisions are kept when the user looks at another screen. */
export function leaveScreen() {
  for (const key of drafts.keys()) if (!key.startsWith("decision:")) drafts.delete(key);
}
/** Fill an input with what was typed before, or else with `value`. */
export function keep(input, saved, name, value) {
  input.value = saved[name] ?? value ?? "";
  input.addEventListener("input", () => { saved[name] = input.value; });
  return input;
}

// ---- talking to the server ----

const MESSAGE = {
  signed_out: "Phiên này đã hết. Hãy chạy lại lệnh mở dashboard.",
  not_found: "Không tìm thấy. Mục này có thể đã bị xóa.",
  trashed: "Đơn này đang ở trong thùng rác. Hãy khôi phục trước.",
  stale: "Phiếu này vừa thay đổi. Trang đã tải lại, bạn xem lại trước khi quyết định.",
  conflict: "Sếp đã quyết định khác cho việc này, nên không duyệt được.",
  too_early: "Chưa đến lúc xóa được mục này.",
  offline: "Không kết nối được với dashboard. Hãy kiểm tra lệnh dashboard còn chạy không.",
};

export class ApiError extends Error {
  constructor(code, detail) {
    super(MESSAGE[code] || `Có lỗi khi xử lý.${detail ? ` Chi tiết: ${detail}` : ""}`);
    this.code = code;
  }
}

async function call(path, options) {
  let response;
  try {
    response = await fetch(path, options);
  } catch {
    throw new ApiError("offline");
  }
  const body = await response.json().catch(() => ({}));
  if (!response.ok) throw new ApiError(body.error, body.message);
  return body;
}
export const get = (path, query = {}) => {
  const given = Object.entries(query).filter(([, value]) => value);
  return call(given.length ? `${path}?${new URLSearchParams(given)}` : path);
};
export const post = (path, body = {}) => call(path, {
  method: "POST", headers: { "Content-Type": "application/json", "X-TVTask": "1" }, body: JSON.stringify(body),
});
/** A path with its ids escaped: at`/api/orders/${id}`. */
export const at = (parts, ...ids) => String.raw({ raw: parts }, ...ids.map(encodeURIComponent));

// ---- messages and questions ----

let hideTimer;
export function toast(text) {
  $("toast").textContent = text;
  $("toast").hidden = false;
  clearTimeout(hideTimer);
  hideTimer = setTimeout(() => { $("toast").hidden = true; }, 7000);
}

/**
 * Ask before an action. `field` adds a text box: {label, match?}. With `match`,
 * the button works only once the same text is typed. Resolves to the text (or
 * true), or to null when the user backs out.
 */
export function confirmBox({ title, text, button, danger, field }) {
  const box = $("dialog");
  return new Promise(resolve => {
    let result = null;
    const input = field && el("input", { autocomplete: "off", required: true });
    const confirm = el("button", { class: danger ? "danger" : "primary" }, button);
    const check = () => { confirm.disabled = Boolean(field) && (field.match ? input.value.trim() !== field.match : !input.value.trim()); };
    input?.addEventListener("input", check);
    check();
    box.replaceChildren(el("form", { onsubmit: event => {
      event.preventDefault();
      result = field ? input.value.trim() : true;
      box.close();
    } }, el("h3", {}, title), el("p", { class: "pre" }, text),
    field && el("label", { class: "field" }, field.label, input),
    el("div", { class: "actions" }, confirm, el("button", { type: "button", onclick: () => box.close() }, "Quay lại"))));
    box.addEventListener("close", () => { box.replaceChildren(); resolve(result); }, { once: true });
    box.showModal();
  });
}
