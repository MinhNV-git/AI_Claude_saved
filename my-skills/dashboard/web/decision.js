// A question from the AI, and the form that answers it.

import {
  DECISION, KIND, at, confirmBox, draft, el, facts, forget, joined, keep, money, number, orderLink, post, quoted, tag, timeText, toast, webLink,
} from "./ui.js";

const PARAM = {
  shop: "Shop", variant: "Phân loại", quantity: "Số lượng", price: "Giá", min_price: "Giá thấp nhất cho khách", target_price: "Giá mục tiêu",
  limit_price: "Giá cao nhất chấp nhận", ship_fee: "Phí ship", total: "Tổng tiền", currency: "Tiền tệ",
  to: "Gửi tới", file: "File báo giá", text: "Nội dung tin nhắn", site: "Trang web", found: "Đang thấy", needed: "Cần",
};
// A decision with `notice` in its params tells the user what stopped the AI. The
// user only picks what to do next, so its params are shown and never edited.
const NOTICE = { login_required: "Cần đăng nhập", security_check: "Cần xác minh bảo mật", voltage: "Kiểm tra điện áp" };
const INTERNAL = new Set(["notice", "action", "link"]);
const IN_BROWSER = new Set(["login_required", "security_check"]);
const MONEY = new Set(["price", "min_price", "target_price", "limit_price", "ship_fee", "total"]);
// Given by the AI and only shown: changing them would be a different piece of work.
const FIXED = new Set(["shop", "to", "currency"]);

const label = field => PARAM[field] || field;
const show = (field, value, currency) => MONEY.has(field) && typeof value === "number" ? money(value, currency)
  : typeof value === "number" ? number(value) : value;
const title = row => NOTICE[row.params.notice] || KIND[row.kind] || row.kind;
const visible = (row, values) => Object.entries(values).filter(([field]) => !(row.params.notice && INTERNAL.has(field)));
const about = row => el("div", { class: "head" }, tag(title(row)),
  el("span", { class: "muted" }, row.order_id && orderLink(row.order_id), " ", timeText(row.created_at)));

/** The page where the user can solve a notice. Only a web address becomes a link. */
function noticeLink(row) {
  const { notice, link } = row.params;
  if (!notice || !/^https?:\/\//i.test(link || "") || !URL.canParse(link)) return null;
  return el("p", {}, "Mở trang: ", webLink(link, new URL(link).host));
}

export const who = name => name === "user" ? "Bạn" : name;

export function paramFacts(row) {
  return facts(visible(row, row.params).map(([field, value]) => [label(field), show(field, value, row.params.currency)]));
}

/** A decision that needs no answer: what was decided, by whom, and what came of it. */
export function decisionSummary(row) {
  const choice = row.answer?.choice;
  return [about(row), el("h3", { class: "wrap" }, row.question),
    el("p", {}, DECISION[row.status] || row.status, row.answered_by && ` · ${who(row.answered_by)}, ${timeText(row.answered_at)}`),
    typeof choice === "number" && el("p", {}, `Đã chọn: ${row.options[choice].label}`),
    paramFacts(row), noticeLink(row), row.answer?.note && el("p", { class: "wrap" }, `Ghi chú: ${row.answer.note}`),
    row.quote && row.quote !== row.question && quoted(row.quote),
    row.status === "approved" && row.expires_at && el("p", { class: "muted" }, `Hết hạn lúc ${timeText(row.expires_at)}`),
    row.result && el("p", { class: "wrap" }, `Kết quả: ${row.result}`)];
}

export function decisionForm(app, row) {
  const { needed, amounts, currencies } = app.state;
  const notice = Boolean(row.params.notice);
  // A file already holds its price and quantity: changing them here would not change the file.
  const isFixed = (field, values) => field in values && (notice || "file" in values || FIXED.has(field));
  const isAmount = field => amounts.includes(field);
  const key = `decision:${row.id}:${row.revision}`;
  const typed = draft(key);
  typed.fields ??= {};
  let choice = typed.choice ?? null;
  const inputs = new Map();
  const box = el("div", { class: "row" });

  // The values that the server will start from, before the user's own changes.
  const base = () => ({ ...row.params, ...(choice === null ? {} : row.options[choice].params) });

  function drawFields() {
    const values = base();
    inputs.clear();
    const fields = new Set([...Object.keys(values), ...(needed[row.kind] || [])]);
    // A price means nothing without its currency, so ask for one that the AI left out.
    if ([...fields].some(field => MONEY.has(field))) fields.add("currency");
    const checks = [];
    box.replaceChildren(...[...fields].filter(field => !isFixed(field, values)).map(field => {
      const input = field === "text" ? el("textarea") : field === "currency"
        ? el("select", {}, el("option", { value: "" }, "Chọn…"), currencies.map(code => el("option", { value: code }, code)))
        : el("input", { inputmode: isAmount(field) && "decimal", autocomplete: "off" });
      keep(input, typed.fields, field, values[field]);
      const hint = el("small");
      const check = () => {
        const text = input.value.trim();
        const shown = isAmount(field) && /^\d+(\.\d+)?$/.test(text) ? show(field, Number(text), values.currency || inputs.get("currency")?.value) : "";
        hint.textContent = shown === text ? "" : shown;
      };
      input.addEventListener("input", () => checks.forEach(run => run()));
      checks.push(check);
      inputs.set(field, input);
      const line = el("label", { class: "field" }, label(field), input, isAmount(field) && hint);
      if (field === "text") line.style.flexBasis = "100%";
      return line;
    }));
    checks.forEach(run => run());
    fixed.replaceChildren(...[facts(visible(row, values).filter(([field]) => isFixed(field, values)).map(([field, value]) => [label(field), show(field, value, values.currency)]))].filter(Boolean));
  }

  /** The user's changes, or null when something is missing or not a number. */
  function changes() {
    const values = base(), changed = {};
    const priced = [...inputs].some(([field, input]) => MONEY.has(field) && input.value.trim());
    for (const [field, input] of inputs) {
      const text = input.value.trim();
      let wrong = "";
      // The store keeps the AI's value for an empty one, so an empty box must not pass.
      if (!text && (field in values || needed[row.kind]?.includes(field) || (field === "currency" && priced))) wrong = `Hãy điền “${label(field)}”.`;
      else if (text && isAmount(field) && !/^\d+(\.\d{1,2})?$/.test(text)) wrong = `“${label(field)}” chỉ gồm chữ số, ví dụ 1500000 hoặc 32.5.`;
      if (wrong) {
        toast(wrong);
        input.focus();
        return null;
      }
      if (text && text !== String(values[field] ?? "")) changed[field] = text;
    }
    const all = { ...values, ...changed };
    if (Number(all.min_price) > Number(all.price)) {
      toast(`“${label("min_price")}” không được lớn hơn “${label("price")}”.`);
      inputs.get("min_price")?.focus();
      return null;
    }
    return changed;
  }

  const note = keep(el("input", { autocomplete: "off" }), typed, "note");
  const fixed = el("div");
  const options = row.options.length > 0 && el("fieldset", { class: "options" }, row.options.map((option, i) =>
    el("label", {}, el("input", { type: "radio", name: row.id, checked: i === choice, onchange: () => {
      choice = typed.choice = i;
      typed.fields = {};
      drawFields();
    } }),
      el("span", {}, option.label, " ", i === row.recommended && tag("AI đề xuất")))));
  drawFields();

  const send = (button, answer, done) => app.act(button, async () => {
    await post(at`/api/decisions/${row.id}/answer`, { revision: row.revision, note: note.value.trim(), ...answer });
    forget(key);
  }, done);
  const noteLine = () => note.value.trim() && `Ghi chú cho AI: ${note.value.trim()}`;

  async function approve(event) {
    const button = event.currentTarget;
    // A reply may also be the user's own words instead of a suggestion.
    if (row.options.length && choice === null && row.kind !== "reply") return toast("Hãy chọn một phương án.");
    const params = changes();
    if (!params) return;
    const all = { ...base(), ...params };
    const lines = visible(row, all).map(([field, value]) =>
      `${label(field)}: ${show(field, isAmount(field) ? Number(value) : value, all.currency)}`);
    const edits = Object.keys(params).filter(field => field in base()).map(label);
    const yes = await confirmBox({
      title: notice ? title(row) : `Duyệt: ${title(row)}?`, button: notice ? "Gửi trả lời" : "Duyệt",
      text: [row.question, "", "AI sẽ làm đúng như sau:", choice !== null && `Phương án: ${row.options[choice].label}`, ...lines,
        edits.length > 0 && `Bạn đã sửa: ${edits.join(", ")}`, noteLine()].filter(line => line || line === "").join("\n"),
    });
    if (yes) send(button, { approve: true, choice, params }, `${notice ? "Đã gửi trả lời." : "Đã duyệt."} Nếu AI đã dừng, hãy nhắn Claude làm tiếp.`);
  }

  async function reject(event) {
    const button = event.currentTarget;
    const yes = await confirmBox({
      title: "Từ chối phiếu này?", button: "Từ chối", danger: true,
      text: [row.question, "", "AI sẽ không làm việc này, và phiếu không mở lại được.", noteLine()].filter(line => line || line === "").join("\n"),
    });
    if (yes) send(button, { approve: false }, "Đã từ chối.");
  }

  return el("section", { class: "card" }, about(row),
    el("h3", { class: "wrap" }, row.question), row.context && el("p", { class: "pre wrap" }, row.context),
    fixed, noticeLink(row), IN_BROWSER.has(row.params.notice)
      && el("p", {}, "Hãy làm việc này trong trình duyệt mà AI đang dùng. Làm ở trình duyệt khác thì AI vẫn bị chặn."),
    "file" in row.params && el("p", {}, "Giá và số lượng đã nằm trong file. Muốn đổi, hãy ghi vào ghi chú rồi bấm Từ chối để AI làm file mới."),
    options, box, el("label", { class: "field" }, "Ghi chú cho AI (không bắt buộc)", note),
    row.expires_at && el("p", { class: "muted" }, `Hết hạn lúc ${timeText(row.expires_at)}`),
    el("div", { class: "actions" }, el("button", { class: "primary", type: "button", onclick: approve }, notice ? "Gửi trả lời" : "Duyệt"),
      el("button", { type: "button", onclick: reject }, "Từ chối")));
}

/** The user's approval that a boss replaced. */
export function overruledCard(row) {
  const boss = row.replacement;
  return el("section", { class: "card alert" }, about(row),
    el("h3", {}, `${who(boss.answered_by)} đã quyết định khác bạn`),
    el("p", { class: "wrap" }, `Bạn đã duyệt: ${joined(row.question, typeof row.answer?.choice === "number" && row.options[row.answer.choice].label)}`),
    el("p", {}, `Lệnh của ${who(boss.answered_by)}, ${timeText(boss.sent_at)}:`), quoted(boss.quote), paramFacts(boss),
    el("p", {}, `AI theo lệnh này. ${DECISION[boss.status] || ""}.`));
}
