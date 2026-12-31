// What the page shows and what it asks the app to do.
"use strict";
const $ = (sel, from = document) => from.querySelector(sel);
const $$ = (sel, from = document) => [...from.querySelectorAll(sel)];
const root = document.documentElement;
const count = (n, word = "chat") => `${n.toLocaleString("en")} ${word}${n === 1 ? "" : "s"}`;
const LANES = { leave: "Leaving", unsure: "Not sure", stay: "Staying" };

let state = {}, chats = [], filter = "all", moved = new Map(), moves = 0, newKeys = false;
let runWall = null, timer = 0, toastTimer = 0, wallFor = null;

function make(tag, props = {}, ...inside) {
  const { data, ...rest } = props, el = Object.assign(document.createElement(tag), rest);
  if (data) Object.assign(el.dataset, data);
  el.append(...inside);
  return el;
}

async function ask(path, data) {
  let reply;
  try {
    reply = await fetch(`/api/${path}`, data === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(data) });
  } catch {
    throw { error: "The app is not running. Start it again, then refresh this page." };
  }
  const body = await reply.json();
  if (!reply.ok) throw body;
  return body;
}

function toast(text, undo) {
  const box = $("#toast");
  box.replaceChildren(make("span", { textContent: text }));
  if (undo) box.append(make("button", { type: "button", textContent: "Undo", onclick: () => { box.classList.remove("show"); undo(); } }));
  box.classList.add("show");
  clearTimeout(toastTimer); toastTimer = setTimeout(() => box.classList.remove("show"), 7000);
}

/* ---- Showing the right part of the page */
const VIEW = { phone: "out", code: "out", password: "out" };

async function show(next) {
  const before = state.stage;
  state = next;
  const view = VIEW[state.stage] || state.stage, changed = before !== state.stage;
  root.dataset.stage = state.stage;
  root.classList.toggle("has-keys", state.has_keys && !newKeys);
  $(".demo-mark").hidden = !state.demo;
  $("#me").textContent = state.name || "Account";
  $$("[data-view]").forEach((v) => { v.hidden = v.dataset.view !== view; });
  $$("[data-when]").forEach((n) => { const w = n.dataset.when; n.hidden = w === "in" ? view === "out" : w !== view; });
  $$("[data-step]").forEach((n) => { n.hidden = n.dataset.step !== state.stage; });

  if (view === "out") {
    $("#hint").textContent = state.hint;
    $("#page-problem").textContent = state.stage === "phone" ? state.error : "";
    openHero();
    if (changed && before) {
      $("#connect").scrollIntoView();
      $(`form[data-step="${state.stage}"] input`).focus({ preventScroll: true });
    }
  } else if (changed) {
    scrollTo({ top: 0, behavior: "instant" });
    if (before) $("#main").focus({ preventScroll: true });
  }
  if (state.stage === "reading") $("#found").textContent = state.found ? `${count(state.found)} so far` : "Asking Telegram";
  if (state.stage === "review" && changed) {
    $("#review-problem").textContent = state.error;
    moved.clear();
    take(await ask("chats"));
  }
  if (state.stage === "leaving") await showRun();
  if (state.stage === "done" && changed) showDone();
  scrolled();
  clearTimeout(timer);
  if (state.stage === "reading" || state.stage === "leaving") timer = setTimeout(refresh, 500);
}

async function refresh() {
  try { await show(await ask("state")); }
  catch (err) { toast(err.error || "Something went wrong. Refresh the page."); timer = setTimeout(refresh, 3000); }
}

/* ---- Sorting */
function take(data) { chats = data.chats; draw(); }

const sixMonths = (() => { const d = new Date(); d.setMonth(d.getMonth() - 6); return d.toISOString().slice(0, 10); })();
const plainText = (s) => s.normalize("NFKD").replace(/\p{M}/gu, "").toLowerCase();

function shown() {
  const words = plainText($("#search").value.trim());
  return chats.filter((c) => (!words || plainText(c.title).includes(words))
    && (filter === "all" || (filter === "quiet" ? c.last_active && c.last_active < sixMonths : c.kind === filter)));
}

function about(c) {
  const bits = [c.kind === "group" ? "Group" : "Channel"];
  if (c.members) bits.push(count(c.members, c.kind === "group" ? "member" : "subscriber"));
  if (c.last_active && c.last_active < sixMonths) bits.push(`quiet since ${new Date(`${c.last_active}T12:00`).toLocaleDateString("en", { month: "long", year: "numeric" })}`);
  else if (c.unread) bits.push(`${c.unread.toLocaleString("en")} unread`);
  return bits.join(", ");
}

const mover = (c, to) => make("button", { type: "button", className: `move to-${to}`, textContent: to === "leave" ? "Leave" : "Keep", ariaLabel: `${to === "leave" ? "Leave" : "Keep"} ${c.title}`, data: { move: to, id: c.id } });

function row(c) {
  const name = c.link ? make("a", { href: c.link, target: "_blank", rel: "noopener noreferrer", textContent: c.title }) : make("span", { textContent: c.title });
  const actions = make("div", { className: "moves" });
  if (!c.locked) {
    if (c.decision !== "leave") actions.append(mover(c, "leave"));
    if (c.decision !== "stay") actions.append(mover(c, "stay"));
  }
  return make("li", { className: moved.get(c.id) === moves && moves ? "landed" : "" },
    make("div", { className: "what" }, make("h3", {}, name), make("p", { textContent: about(c) }), make("p", { className: "why", textContent: c.reason })), actions);
}

function draw() {
  const visible = shown(), narrowed = visible.length < chats.length;
  for (const [lane, label] of Object.entries(LANES)) {
    const box = $(`.lane.${lane}`), mine = visible.filter((c) => c.decision === lane);
    mine.sort((a, b) => (moved.get(b.id) || 0) - (moved.get(a.id) || 0));
    $("h2", box).textContent = `${label} ${mine.length}`;
    $(`[data-tab="${lane}"]`).textContent = `${label} ${mine.length}`;
    $("ul", box).replaceChildren(...(mine.length ? mine.map(row) : [make("li", { className: "none", textContent: narrowed ? "Nothing here matches your search." : { leave: "Nothing is leaving yet. Press Leave on a chat to move it here.", unsure: "Everything is sorted.", stay: "Nothing is staying yet." }[lane] })]));
    const free = mine.filter((c) => !c.locked), all = $(".all", box);
    all.replaceChildren();
    if (free.length > 1) {
      const bulk = (to) => make("button", { type: "button", className: "move", textContent: `${to === "leave" ? "Leave" : "Keep"} ${narrowed ? `these ${free.length}` : "all"}`, data: { move: to, bulk: lane } });
      if (lane === "unsure") all.append(bulk("leave"), bulk("stay"));
      if (lane === "leave") all.append(bulk("stay"));
    }
  }
  const go = chats.filter((c) => c.decision === "leave").length;
  $("#tally-all").textContent = `You are in ${count(chats.length)}`;
  $("#tally-go").textContent = go ? `and leaving ${go}` : "and leaving none";
  $(".tally h1").style.setProperty("--w", `${50 + 60 * (chats.length ? go / chats.length : 0)}%`);
  $("#open-leave").textContent = `Leave ${count(go)}`; $("#open-leave").disabled = !go;
  $("#act-say").textContent = go ? `This will take ${howLong(go)}. You see the full list first.` : "Move a chat to Leaving to start.";
  $$("[data-tab]").forEach((t) => t.setAttribute("aria-pressed", String(t.dataset.tab === $(".lanes").dataset.lane)));
}

function howLong(n) {
  const s = n * (state.pause + 0.6);
  return s < 50 ? "less than a minute" : `about ${count(Math.round(s / 60) || 1, "minute")}`;
}

async function decide(ids, to, say) {
  const old = new Map(chats.filter((c) => ids.includes(c.id)).map((c) => [c.id, c.decision]));
  moves += 1; ids.forEach((id) => moved.set(id, moves));
  try {
    take(await ask("decide", { ids, decision: to }));
    if (say) toast(say, async () => {
      for (const lane of new Set(old.values())) await decide([...old].filter(([, was]) => was === lane).map(([id]) => id), lane);
    });
  } catch (err) { toast(err.error); }
}

/* ---- Leaving */
async function showRun() {
  const run = state.run, left = run.left.length, tried = left + run.failed.length;
  if (wallFor !== run.queue[0].id + run.total) {
    wallFor = run.queue[0].id + run.total;
    const list = (await ask("chats")).chats, going = new Set(run.queue.map((c) => c.id));
    const staying = list.filter((c) => !going.has(c.id)).slice(0, 140);
    // Mix the two so every row has names that go and names that stay
    const items = run.queue.map((c) => ({ ...c, spam: true })), step = (items.length + staying.length) / (staying.length || 1);
    staying.forEach((c, i) => items.splice(Math.floor(i * step), 0, { id: c.id, title: c.title }));
    runWall ||= new Wall($("#run-wall"));
    runWall.fill(items);
  }
  run.left.forEach((c) => runWall.leave(c.id));
  $("#run-count").textContent = `Left ${left} of ${run.total}`;
  $(".run h1").style.setProperty("--w", `${50 + 60 * left / run.total}%`);
  $("#run-say").textContent = run.note || (tried < run.total ? `${howLong(run.total - tried).replace(/^./, (l) => l.toUpperCase())} to go. You can switch to another tab, but keep the app running.` : "Finishing");
}

const leftRow = (c) => make("li", {}, make("span", { textContent: c.title }), c.link ? make("a", { href: c.link, target: "_blank", rel: "noopener noreferrer", textContent: "Rejoin", ariaLabel: `Rejoin ${c.title}` }) : make("small", { textContent: "Needs an invite" }));

function showDone() {
  const run = state.run; wallFor = null;
  $("#done-count").textContent = `You left ${count(run.left.length)}`;
  $("#done-say").textContent = run.note || (run.stopped ? `You stopped with ${count(run.total - run.left.length - run.failed.length)} still on the list.` : run.failed.length ? "Everything else on your list is done." : "Your list is done. The quiet starts now.");
  $("#done-left").hidden = !run.left.length; $("#done-failed").hidden = !run.failed.length;
  $("#done-left ul").replaceChildren(...run.left.map(leftRow));
  $("#done-failed ul").replaceChildren(...run.failed.map((c) => make("li", {}, make("span", { textContent: c.title }), make("small", { textContent: c.why }))));
}

/* ---- Everything you can press */
const DO = {
  "new-keys": () => { newKeys = true; root.classList.remove("has-keys"); $("[name=api_id]").focus(); },
  back: async () => show(await ask("back", {})),
  read: async () => show(await ask("read", {})),
  stop: async (button) => { button.disabled = true; button.textContent = "Stopping"; await ask("stop", {}); },
  "sign-out": async () => { newKeys = false; await show(await ask("sign-out", {})); toast("Logged out. The login is deleted from this computer."); },
  words: async () => {
    const words = await ask("words"), form = $("#words form");
    for (const kind in words) form.elements[kind].value = words[kind].join(", ");
    $("#words").showModal();
  },
  history: async () => {
    const { left } = await ask("history");
    $("#history ul").replaceChildren(...(left.length ? left.map(leftRow) : [make("li", { textContent: "Nothing yet. Chats you leave are listed here." })]));
    $("#history").showModal();
  },
};

document.addEventListener("click", async (e) => {
  const button = e.target.closest("button");
  if (!button) return;
  const { move, id, bulk, tab } = button.dataset;
  if (button.dataset.do) {
    closeMenus();
    try { await DO[button.dataset.do](button); } catch (err) { toast(err.error || "That did not work. Refresh the page."); }
  } else if (button.dataset.close !== undefined) button.closest("dialog").close();
  else if (bulk) {
    const ids = shown().filter((c) => c.decision === bulk && !c.locked).map((c) => c.id);
    await decide(ids, move, `Moved ${count(ids.length)} to ${LANES[move]}.`);
  } else if (move) {
    // Keep the keyboard where it was: on the next chat in the same list
    const li = button.closest("li"), list = li.parentElement, place = [...list.children].indexOf(li);
    await decide([id], move, `Moved ${chats.find((c) => c.id === id).title} to ${LANES[move]}.`);
    const next = list.children[Math.min(place, list.children.length - 1)];
    (next && $("button", next) || $("#search")).focus({ preventScroll: true });
  } else if (tab) { $(".lanes").dataset.lane = tab; draw(); }
  else if (button.dataset.filter) {
    filter = button.dataset.filter;
    $$("[data-filter]").forEach((b) => b.setAttribute("aria-pressed", String(b === button))); draw();
  } else if (button.id === "open-leave") {
    const go = chats.filter((c) => c.decision === "leave"), box = $("#confirm");
    $("#confirm-title").textContent = `Leave ${count(go.length)}?`;
    $(".names", box).replaceChildren(...go.map((c) => make("li", { textContent: c.title })));
    box.dataset.ids = JSON.stringify(go.map((c) => c.id));
    $("input", box).value = ""; $(".problem", box).textContent = "";
    box.showModal(); $("input", box).focus();
  }
});
$("#search").addEventListener("input", draw);
new ResizeObserver(([e]) => root.style.setProperty("--tools", `${Math.floor(e.target.offsetHeight)}px`)).observe($(".tools"));

const SEND = {
  connect: async (d) => { const next = await ask("connect", root.classList.contains("has-keys") ? { phone: d.phone } : d); newKeys = false; return next; },
  code: (d) => ask("code", d),
  password: (d) => ask("password", d),
  leave: (d) => ask("leave", { ids: JSON.parse($("#confirm").dataset.ids), typed: d.typed.trim() }),
  words: (d) => ask("words", d),
};
document.addEventListener("submit", async (e) => {
  e.preventDefault();
  const form = e.target, kind = form.dataset.form, button = $("button.button", form), dialog = form.closest("dialog");
  const problem = dialog ? $(".problem", form) : $("#page-problem");
  if (form.dataset.busy) return;
  form.dataset.busy = "1"; button.setAttribute("aria-busy", "true"); problem.textContent = "";
  $$("[aria-invalid]", form).forEach((n) => n.removeAttribute("aria-invalid"));
  try {
    const next = await SEND[kind](Object.fromEntries(new FormData(form)));
    if (dialog) dialog.close();
    if (kind === "code" || kind === "password") form.reset();
    if (kind === "words") { take(next); toast("Saved the words."); }
    else {
      if (kind === "leave") { const stop = $('[data-do="stop"]'); stop.disabled = false; stop.textContent = "Stop after this one"; }
      await show(next);
    }
  } catch (err) {
    problem.textContent = err.error || "That did not work. Refresh the page and try again.";
    const field = err.field && form.elements[err.field];
    if (field) { field.setAttribute("aria-invalid", "true"); field.focus(); }
  } finally { delete form.dataset.busy; button.removeAttribute("aria-busy"); }
});

document.fonts.load("800 20px Anybody").catch(() => {}).then(refresh);
