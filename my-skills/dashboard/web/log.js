// "Nhật ký": search, export, and the trash.

import { EVENT, STATUS, at, confirmBox, customerText, draft, el, empty, get, keep, orderLink, post, timeText, toast } from "./ui.js";
import { eventLine } from "./events.js";

const tabs = () => el("p", { class: "row tabs" }, el("a", { href: "#/log" }, "Tìm trong log"), el("a", { href: "#/trash" }, "Thùng rác"),
  el("a", { href: "/api/export", download: true }, "Xuất Excel (CSV)"));

export async function showLog(app, { query }) {
  const [page, { customers }] = await Promise.all([get("/api/history", query), get("/api/customers")]);
  const pick = (first, options) => el("select", {}, el("option", { value: "" }, first), options.map(([value, text]) => el("option", { value }, text)));
  const fields = {
    text: el("input", { type: "search", autocomplete: "off" }), order_id: el("input", { autocomplete: "off" }),
    kind: pick("Tất cả", Object.entries(EVENT)), customer: pick("Tất cả", customers.map(customer => [customer.code, customerText(customer)])),
    since: el("input", { type: "date" }), until: el("input", { type: "date" }),
  };
  const names = { text: "Từ khóa", order_id: "Mã đơn", kind: "Loại", customer: "Khách", since: "Từ ngày", until: "Đến ngày" };
  for (const [name, input] of Object.entries(fields)) keep(input, draft("log"), name, query[name]);
  const go = event => {
    event.preventDefault();
    const given = Object.entries(fields).map(([name, input]) => [name, input.value.trim()]).filter(([, value]) => value);
    const hash = `#/log?${new URLSearchParams(given)}`;
    if (hash === location.hash) app.draw(); else location.hash = hash;
  };
  const list = el("ul", { class: "list" }, page.events.map(event => eventLine(app, event)));
  let last = page.events.at(-1)?.seq;
  const more = el("button", { type: "button", onclick: async () => {
    more.disabled = true;
    try {
      const next = await get("/api/history", { ...query, before: last });
      list.append(...next.events.map(event => eventLine(app, event)));
      last = next.events.at(-1)?.seq;
      more.hidden = !next.more;
    } catch (error) {
      toast(error.message);
    } finally {
      more.disabled = false;
    }
  } }, "Xem thêm");
  return [el("h1", {}, "Nhật ký"), tabs(),
    el("form", { class: "card row", role: "search", onsubmit: go },
      Object.entries(fields).map(([name, input]) => el("label", { class: "field" }, names[name], input)),
      el("button", { class: "primary" }, "Tìm"), el("a", { href: "#/log" }, "Bỏ lọc")),
    el("section", { class: "card" }, page.events.length ? list : empty("Không có bản ghi nào."), page.more && el("div", { class: "actions" }, more))];
}

export async function showTrash(app) {
  const orders = await get("/api/trash");
  return [el("h1", {}, "Thùng rác"), tabs(),
    el("p", {}, "Đơn đã xong được giữ 6 tháng rồi tự vào đây. Sau 30 ngày trong thùng rác, bạn có thể xóa hẳn."),
    orders.length ? orders.map(order => {
      const restore = event => app.act(event.currentTarget, () => post(at`/api/orders/${order.id}/restore`), "Đã khôi phục. Đơn được giữ thêm 6 tháng.");
      const purge = async event => {
        const button = event.currentTarget;
        const confirm = await confirmBox({
          title: "Xóa hẳn đơn này?", danger: true, button: "Xóa hẳn", field: { label: `Gõ ${order.id} để xác nhận`, match: order.id },
          text: `${order.title}\n\nĐơn, ảnh và các bản sao lưu của đơn sẽ mất và không lấy lại được.`,
        });
        if (confirm) app.act(button, () => post(at`/api/orders/${order.id}/purge`, { confirm }), "Đã xóa hẳn.");
      };
      return el("section", { class: "card" }, el("div", { class: "head" }, el("h3", {}, orderLink(order.id, order.title)), el("span", { class: "muted" }, order.id)),
        el("p", {}, `Khách ${customerText(order)} · ${STATUS[order.status] || order.status} ${timeText(order.finished_at)}`),
        el("p", { class: "muted" }, order.deletable ? "Đã đủ 30 ngày trong thùng rác." : `Xóa hẳn được từ ${timeText(order.deletable_at)}.`),
        el("div", { class: "actions" }, el("button", { type: "button", onclick: restore }, "Khôi phục"),
          order.deletable && el("button", { type: "button", class: "danger", onclick: purge }, "Xóa hẳn")));
    }) : empty("Thùng rác trống.")];
}
