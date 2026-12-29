// The frame around the screens: navigation, refreshing and the pause button.

import { $, ApiError, el, get, joined, leaveScreen, post, toast } from "./ui.js";
import { showOrders } from "./board.js";
import { showToday } from "./today.js";
import { showCustomers, showOrder } from "./orders.js";
import { showShop, showShops } from "./shops.js";
import { showLog, showTrash } from "./log.js";

const SCREENS = {
  orders: [showOrders, "orders"], order: [showOrder, "orders"], today: [showToday, "today"], customers: [showCustomers, "customers"],
  shops: [showShops, "shops"], shop: [showShop, "shops"], log: [showLog, "log"], trash: [showTrash, "log"],
};
const POLL_MS = 4000;

let state = null;
let shownVersion = null;  // The version of what is on the screen.
let drawing = 0;
let edited = false;       // The user is typing, and a redraw would get in the way.
let problem = "";

const app = {
  get state() { return state; },
  draw,
  /** Run a write from a button, then show the new situation. */
  async act(button, work, done, show = draw) {
    button.disabled = true;
    try {
      const result = await work();
      await show();
      if (done) toast(done);
      return result;
    } catch (error) {
      if (!(error instanceof ApiError)) throw error;
      if (["stale", "conflict", "not_found"].includes(error.code)) await draw();
      toast(error.message);
      return null;
    } finally {
      button.disabled = false;
    }
  },
};

function address() {
  const [path, query] = location.hash.replace(/^#\/?/, "").split("?");
  const [name, id] = path.split("/");
  return { name: SCREENS[name] ? name : "orders", id: id && decodeURIComponent(id), query: Object.fromEntries(new URLSearchParams(query)) };
}

async function draw() {
  const turn = ++drawing;
  const { name, id, query } = address();
  const [screen, section] = SCREENS[name];
  try {
    // Read the version first: a write during loading then causes one more redraw.
    const latest = await get("/api/state");
    state = latest;
    const content = await screen(app, { id, query });
    if (turn !== drawing) return;
    $("main").replaceChildren(...[content].flat(Infinity).filter(Boolean));
    shownVersion = latest.version;
    edited = false;
    problem = "";
  } catch (error) {
    if (turn !== drawing) return;
    if (!(error instanceof ApiError)) throw error;
    $("main").replaceChildren(el("p", {}, error.message));
    shownVersion = null;
  }
  for (const link of $("nav").children) {
    if (link.hash === `#/${section}`) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
  drawFrame();
}

function drawFrame() {
  const paused = state?.settings.paused;
  const calls = state && joined(state.waiting > 0 && `${state.waiting} phiếu chờ trả lời`, state.issues > 0 && `${state.issues} vấn đề cần xem`);
  // Seen in the browser's tab bar while the user works in another tab.
  document.title = calls ? `(${state.waiting + state.issues}) TVTask` : "TVTask";
  const banner = (...content) => el("div", { class: "banner" }, content);
  $("banners").replaceChildren(...[
    problem && banner(problem),
    state?.sample && banner("Dữ liệu mẫu: mọi khách, shop, đơn và số tiền ở đây đều là giả."),
    calls && address().name !== "today" && banner(`AI cần bạn: ${calls}.`, el("a", { class: "link", href: "#/today" }, "Xem")),
    paused && banner("AI đang tạm dừng: các phiếu đã duyệt chưa được thực hiện."),
    state && shownVersion !== null && state.version !== shownVersion
      && banner("Có dữ liệu mới.", el("button", { class: "link", type: "button", onclick: draw }, "Tải lại")),
  ].filter(Boolean));
  $("pause").hidden = !state;
  $("pause").textContent = paused ? "Cho AI chạy tiếp" : "Tạm dừng AI";
}

async function refresh() {
  try {
    state = await get("/api/state");
    problem = "";
    const busy = edited || $("dialog").open;
    if (state.version !== shownVersion && !busy) await draw();
    else drawFrame();
  } catch (error) {
    if (!(error instanceof ApiError)) throw error;
    problem = error.message;
    drawFrame();
  }
}

async function poll() {
  try {
    await refresh();  // Also in a background tab, to keep the count in its title right.
  } finally {
    setTimeout(poll, POLL_MS);
  }
}

$("main").addEventListener("input", () => { edited = true; });
$("pause").addEventListener("click", event => {
  const paused = !state.settings.paused;
  app.act(event.currentTarget, () => post("/api/paused", { paused }), "", refresh);
});
addEventListener("hashchange", async () => {
  leaveScreen();
  await draw();
  scrollTo(0, 0);
  $("main").focus({ preventScroll: true });
});
draw().then(() => setTimeout(poll, POLL_MS));
