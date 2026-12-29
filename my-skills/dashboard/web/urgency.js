// How urgent an order is, in words. The server works out the level and the
// reasons; app.css gives each level its color.

import { dayText, el, joined, number, timeText } from "./ui.js";

export const LEVELS = ["Rất gấp", "Gấp", "Cần để ý", "Bình thường"];

function reasonText(reason) {
  switch (reason.kind) {
    case "order_late": return `Quá hạn giao từ ${dayText(reason.since)}`;
    case "due": return reason.days === 0 ? "Hạn giao hôm nay" : reason.days === 1 ? "Hạn giao ngày mai" : `Còn ${number(reason.days)} ngày đến hạn giao`;
    case "customer_waiting": return `Khách chờ trả lời từ ${timeText(reason.since)}`;
    case "failed": return reason.count === 1 ? `AI làm không được: ${reason.result}` : `${number(reason.count)} việc AI làm không được, mới nhất: ${reason.result}`;
    case "overruled": return "Sếp quyết định khác bạn";
    case "decision": return `${number(reason.count)} phiếu chờ bạn quyết định`;
    case "issue": return `${number(reason.count)} vấn đề chưa xử lý`;
    case "delivery_late": return joined(`Hàng về trễ, hẹn ${dayText(reason.since)}`, reason.shop);
    case "shop_waiting": return `${reason.shop} chưa trả lời từ ${timeText(reason.since)}`;
    default: return reason.kind;
  }
}

export const levelClass = urgency => urgency ? `level-${urgency.level}` : "level-done";
export const levelTag = urgency => el("span", { class: "level" }, urgency ? LEVELS[urgency.level] : "Đã xong");
export const reasonChips = urgency => urgency?.reasons.length > 0
  && el("span", { class: "chips" }, urgency.reasons.map(reason => el("span", { class: "chip" }, reasonText(reason))));
