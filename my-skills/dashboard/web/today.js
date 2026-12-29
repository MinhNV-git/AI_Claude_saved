// "Hôm nay": what needs the user, what waits, and the report of any day.

import {
  EVENT, STATUS, at, confirmBox, customerText, dayText, draft, el, empty, fold, forget, get, isoDay, joined, keep, number, orderLink, post, tag,
  timeText, toast,
} from "./ui.js";
import { decisionForm, decisionSummary, overruledCard } from "./decision.js";
import { describe } from "./events.js";

function reminderText(row) {
  switch (row.kind) {
    case "customer_waiting": return [`Khách ${row.customer_code || ""} chờ trả lời từ ${timeText(row.since)}`, row.summary];
    case "shop_waiting": return [`${row.shop} (${row.platform}) chưa trả lời từ ${timeText(row.since)}`, row.summary];
    case "delivery_late": return [`Hàng của ${row.shop} (${row.platform}) hẹn về ${dayText(row.since)} nhưng chưa về`, row.summary && `Mã vận đơn ${row.summary}`];
    case "order_late": return [`Đơn quá hạn giao khách ${dayText(row.since)}`, row.summary];
    default: return [row.kind, row.summary];
  }
}

function reminderSettings(app) {
  const { customer_waiting_hours: customer, shop_waiting_hours: shop } = app.state.settings.reminders;
  const inputs = [customer, shop].map((value, i) =>
    keep(el("input", { inputmode: "decimal", size: 6 }), draft("reminders"), i, value));
  return fold("reminders", "Đổi mốc nhắc", el("form", { class: "row", onsubmit: event => {
    event.preventDefault();
    const [customer_waiting_hours, shop_waiting_hours] = inputs.map(input => input.value.trim());
    if (![customer_waiting_hours, shop_waiting_hours].every(text => /^\d+(\.\d{1,2})?$/.test(text))) return toast("Số giờ chỉ gồm chữ số, ví dụ 2 hoặc 1.5.");
    app.act(event.submitter, async () => {
      await post("/api/reminders", { customer_waiting_hours, shop_waiting_hours });
      forget("reminders");
    }, "Đã lưu mốc nhắc.");
  } }, el("label", { class: "field" }, "Khách chờ quá (giờ)", inputs[0]),
  el("label", { class: "field" }, "Shop chưa trả lời quá (giờ)", inputs[1]), el("button", {}, "Lưu")));
}

function issueLine(app, issue) {
  async function resolve(event) {
    const button = event.currentTarget;
    const resolution = await confirmBox({ title: "Vấn đề đã xử lý xong?", text: issue.summary, button: "Đã xử lý", field: { label: "Đã xử lý thế nào?" } });
    if (resolution) app.act(button, () => post(at`/api/issues/${issue.id}/resolve`, { resolution }), "Đã đóng vấn đề.");
  }
  return el("li", {}, el("div", { class: "head" }, el("span", { class: "wrap" }, issue.summary),
    el("button", { class: "link", type: "button", onclick: resolve }, "Đã xử lý")),
  el("div", { class: "muted" }, issue.order_id && orderLink(issue.order_id), " ", timeText(issue.created_at)));
}

function daily(report) {
  const count = type => report.counts[type] || 0;
  const today = isoDay(new Date());
  const pick = el("input", { type: "date", max: today, "aria-label": "Ngày báo cáo", onchange: event => {
    event.stopPropagation();
    if (event.target.value) location.hash = `#/today?day=${event.target.value}`;
  } });
  pick.value = report.day;
  const needs = report.decisions.length + report.issues.length;
  return [el("h2", { class: "head" }, el("span", {}, `Báo cáo ngày ${dayText(report.day)}`), pick),
    el("section", { class: "card" },
      el("p", {}, joined(`${number(count("order"))} đơn mới`, `${number(count("purchase"))} lần đặt hàng`,
        `${number(count("customer_message"))} trao đổi với khách`, `${number(count("shop_message"))} trao đổi với shop`)),
      el("h4", {}, `Việc đã xong (${report.done.length})`),
      report.done.length ? el("ul", { class: "list" }, report.done.map(row => el("li", {}, tag(EVENT[row.type] || row.type), " ", describe(row),
        el("div", { class: "muted" }, row.order_id && orderLink(row.order_id), " ", joined(row.customer_code, timeText(row.ts))))))
        : empty("Chưa có việc nào."),
      el("h4", {}, `Đơn đang làm khi hết ngày (${report.open_orders.length})`),
      report.open_orders.length ? el("ul", { class: "list" }, report.open_orders.map(order => el("li", {}, orderLink(order.id, order.title),
        el("div", { class: "muted" }, joined(customerText(order), STATUS[order.status] || order.status))))) : empty("Không có đơn nào."),
      el("h4", {}, `Cần bạn xử lý khi hết ngày (${needs})`),
      needs ? el("ul", { class: "list" }, [...report.decisions.map(row => row.question), ...report.issues.map(row => row.summary)]
        .map(text => el("li", {}, text))) : empty("Không có việc nào."))];
}

export async function showToday(app, { query }) {
  const data = await get("/api/today", { day: query.day });
  const { waiting, working, failed, overruled, reminders, issues } = data;
  return [el("h1", {}, "Hôm nay"),
    overruled.length > 0 && [el("h2", {}, "Sếp quyết định khác bạn"), overruled.map(overruledCard)],
    issues.length > 0 && [el("h2", {}, `Vấn đề AI báo (${issues.length})`),
      el("section", { class: "card alert" }, el("ul", { class: "list" }, issues.map(issue => issueLine(app, issue))))],
    el("h2", {}, `Chờ bạn quyết định (${waiting.length})`),
    waiting.length ? waiting.map(row => decisionForm(app, row)) : empty("Không có phiếu nào đang chờ."),
    el("h2", {}, `Nhắc việc (${reminders.length})`),
    el("section", { class: "card" }, reminders.length ? el("ul", { class: "list" },
      reminders.map(row => {
        const [title, detail] = reminderText(row);
        return el("li", {}, title, el("div", { class: "muted" }, row.order_id && orderLink(row.order_id), " ", detail));
      })) : empty("Không có việc nào quá hạn."), reminderSettings(app)),
    failed.length > 0 && [el("h2", {}, "AI làm không được trong 7 ngày qua"), failed.map(row => el("section", { class: "card alert" }, decisionSummary(row)))],
    working.length > 0 && [el("h2", {}, `AI đang và sẽ làm (${working.length})`),
      working.some(row => row.status === "approved") && el("p", { class: "muted" },
        "AI chỉ làm các phiếu đã duyệt khi đang chạy. Nếu AI đã dừng, hãy nhắn Claude làm tiếp trước khi phiếu hết hạn."),
      working.map(row => el("section", { class: "card" }, decisionSummary(row)))],
    daily(data.daily)];
}
