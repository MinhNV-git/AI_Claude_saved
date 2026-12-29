// One line of the log, in words.

import {
  EVENT, FIELD, STATUS, VOIDABLE, at, confirmBox, customerText, dayText, el, fieldValue, joined, money, number,
  orderLink, post, quoted, tag, time,
} from "./ui.js";

const PURCHASE = {
  site_order_no: "mã đơn trên web", ship_fee: "phí ship", tracking_code: "mã vận đơn", due_date: "hẹn về",
  arrived_date: "đã về", note: "ghi chú",
};

export function describe(event) {
  const { data, summary } = event;
  switch (event.type) {
    case "status": return joined(STATUS[data.status] || summary, money(data.total, data.currency), data.note);
    case "item": case "item_change":
      return Object.keys(FIELD).filter(field => field in data && !(field === "currency" && "target_price" in data))
        .map(field => [`${FIELD[field].toLowerCase()}: `, fieldValue(field, data[field], data.currency)])
        .flatMap((part, i) => i ? [", ", ...part] : part);
    case "offer": return joined(data.title, data.shop, data.platform, money(data.price, data.currency), data.variant);
    case "purchase": return joined(data.shop, data.platform, `${number(data.quantity)} × ${money(data.price, data.currency)}`, data.site_order_no);
    case "purchase_change":
      return Object.entries(PURCHASE).filter(([field]) => field in data).map(([field, name]) =>
        `${name}: ${data[field] === null ? "bỏ" : field.endsWith("_date") ? dayText(data[field]) : data[field]}`).join(", ");
    case "customer_message": return `${data.direction === "in" ? "Khách nhắn" : "Gửi khách"}: ${summary}`;
    case "shop_message": return `${data.direction === "in" ? `${data.shop} nhắn` : `Gửi ${data.shop}`}: ${summary}`;
    case "decision_answer": return summary.replace(/^approved: /, "Bạn duyệt: ").replace(/^rejected: /, "Bạn từ chối: ");
    case "decision_result": return `${data.ok ? "Xong" : "Không được"}: ${summary}`;
    case "receiver": return "Đã lưu thông tin người nhận";
    case "brief": return "Đã cập nhật tóm tắt đơn";
    case "paused": return "Bạn đã tạm dừng AI";
    case "resumed": return "Bạn cho AI chạy tiếp";
    case "reorder": return `Theo món ${data.item_id}`;
    case "trashed": return "Đã lưu đủ 6 tháng";
    case "restored": return "Lấy lại từ thùng rác";
    default: return summary;
  }
}

export function eventLine(app, event, { withOrder = true } = {}) {
  async function mark(click) {
    const button = click.currentTarget;
    const reason = await confirmBox({
      title: "Đánh dấu bản ghi này là sai?", button: "Đánh dấu ghi sai", field: { label: "Sai ở đâu?" },
      text: "Bản ghi không còn được tính, nhưng vẫn nằm trong lịch sử của đơn. Nếu là món hàng đã có thay đổi sau đó, hãy đánh dấu các thay đổi trước.",
    });
    if (reason) app.act(button, () => post(at`/api/events/${event.id}/void`, { reason }), "Đã đánh dấu.");
  }
  return el("li", {},
    el("div", { class: "head" }, el("span", {}, tag(EVENT[event.type] || event.type), " ",
      withOrder && event.order_id ? orderLink(event.order_id) : "", " ",
      withOrder && el("span", { class: "muted" }, customerText(event))), time(event.ts)),
    el("div", { class: event.voided && "voided" }, describe(event)), quoted(event.data.quote),
    el("div", { class: "muted" }, `Ghi bởi: ${event.source}`, event.voided ? " · đã đánh dấu ghi sai" : "",
      VOIDABLE.has(event.type) && !event.voided && event.id
        && [" · ", el("button", { class: "link", type: "button", onclick: mark }, "Ghi sai?")]));
}
