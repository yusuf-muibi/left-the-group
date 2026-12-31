// Everything that moves. Under reduced motion it all stays still and still works.
"use strict";
const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
const mouse = matchMedia("(hover: hover) and (pointer: fine)").matches;
const clamp = (n, low, high) => Math.min(high, Math.max(low, n));

/* A wall of chat names packed edge to edge. Names start crushed together. When one
   goes, the rest of its row widens to fill the space it left. The typeface has a
   width axis from 50 to 150, so each row is solved to fit exactly. */
class Wall {
  constructor(box, { rows = 0, size = 0 } = {}) {
    this.box = box; this.rows = []; this.maxRows = rows; this.size = size; this.names = new Map();
    let width = 0;
    new ResizeObserver(([e]) => {
      if (this.items && e.contentRect.width && Math.abs(e.contentRect.width - width) > 4) { width = e.contentRect.width; this.fill(this.items); }
    }).observe(box);
    if (mouse && !calm) {
      let frame = 0;
      box.addEventListener("pointermove", (e) => { this.at = [e.clientX, e.clientY]; frame ||= requestAnimationFrame(() => { frame = 0; this.light(); }); }, { passive: true });
      box.addEventListener("pointerleave", () => { this.at = null; this.light(); });
    }
  }
  fill(items) {
    this.items = items; this.rows = []; this.names.clear(); this.box.textContent = "";
    const width = this.box.clientWidth;
    if (!width || !items.length) return;
    if (!this.size) {
      const letters = items.reduce((n, i) => n + i.title.length + 2, 0);
      this.box.style.setProperty("--size", `${clamp(Math.sqrt(width * innerHeight * 0.55 / (letters * 0.5)), 15, 76)}px`);
    }
    // Measure every name once at each end of the width axis
    const made = items.map((item) => {
      const el = document.createElement("span");
      el.textContent = item.title; el.className = item.spam ? "spam" : "";
      return { el, item, gone: false };
    });
    const bench = document.createElement("div"); bench.className = "wall-row bench";
    bench.append(...made.map((n) => n.el)); this.box.append(bench);
    for (const [key, wide] of [["low", 50], ["high", 150]]) {
      made.forEach((n) => { n.el.style.fontStretch = `${wide}%`; });
      made.forEach((n) => { n[key] = n.el.getBoundingClientRect().width; });
    }
    this.gap = parseFloat(getComputedStyle(made[0].el).marginRight) || 0;
    let row = [], used = 0;
    const close = () => { if (row.length) this.rows.push({ names: row }); row = []; used = 0; };
    for (const name of made) {
      if (row.length && used + name.low + this.gap > width * 0.86) { close(); if (this.maxRows && this.rows.length >= this.maxRows) break; }
      row.push(name); used += name.low + this.gap;
    }
    if (!this.maxRows || this.rows.length < this.maxRows) close();
    bench.remove();
    for (const r of this.rows) {
      r.el = document.createElement("div"); r.el.className = "wall-row";
      r.el.append(...r.names.map((n) => n.el)); this.box.append(r.el);
      r.names.forEach((n) => { n.row = r; if (n.item.id) this.names.set(n.item.id, n); if (n.item.gone) this.drop(n, true); });
      this.fit(r);
    }
  }
  fit(row, pull) {
    const alive = row.names.filter((n) => !n.gone);
    row.el.classList.toggle("empty", !alive.length);
    const room = this.box.clientWidth - alive.reduce((s, n) => s + n.low + this.gap, 0);
    const want = alive.map((n) => (pull ? pull(n) : 1));
    const need = alive.reduce((s, n, i) => s + want[i] * (n.high - n.low), 0) || 1;
    alive.forEach((n, i) => { n.el.style.fontStretch = `${50 + 100 * clamp(want[i] * room / need, 0, 1)}%`; });
  }
  drop(name, now) {
    name.gone = true;
    name.el.style.width = `${name.el.getBoundingClientRect().width}px`;
    void name.el.offsetWidth;
    name.el.classList.add("gone");
    if (now) name.el.classList.add("now");
  }
  leave(id) {
    const name = this.names.get(id);
    if (!name || name.gone) return;
    name.el.classList.add("struck");
    setTimeout(() => { this.drop(name); this.fit(name.row); }, calm ? 0 : 450);
  }
  light() {
    for (const row of this.rows) {
      const r = row.el.getBoundingClientRect(), dy = this.at ? this.at[1] - r.top - r.height / 2 : 0;
      const near = this.at && Math.abs(dy) < 210;
      if (!near) { if (row.lit) { row.lit = false; row.names.forEach((n) => n.el.style.removeProperty("--lit")); this.fit(row); } continue; }
      row.lit = true;
      const spots = row.names.map((n) => { const b = n.el.getBoundingClientRect(); return b.left + b.width / 2; });
      this.fit(row, (n) => { const dx = this.at[0] - spots[row.names.indexOf(n)], pull = Math.exp(-(dx * dx + dy * dy) / 32000); n.el.style.setProperty("--lit", `${Math.round(pull * 100)}%`); return 0.25 + 4 * pull; });
    }
  }
}

/* The opening: the spam goes, and everything left breathes out. */
const HERO = "Crypto Pump VIP|Python Lagos|Class of 2019|Sure Odds Daily|Family|Study Group|Airdrop Hunters|Book Club|Forex Kings|Alumni Network|Football Boys|Double Your Money|Estate Block C|Wedding Planning|Hot Deals 24/7|Chess Players|Signals Pro|Night Owls|Design Critique|NFT Presale|Free Data Now|Casino Bonus|Memes Memes Memes|Research Methods|Loan in 5 Minutes|Chess Openings|Trading Room|Photography Walks|Earn From Home|Women in Engineering|Bitcoin Club|Hiking Sundays|Jackpot Tips|Scholarship Alerts|Buy and Sell|Choir Practice|Investment Circle|Thesis Help|Cheap Airtime|Language Exchange".split("|");
const HERO_SPAM = /crypto|odds|airdrop|forex|double|deals|signals|nft|free|casino|memes|loan|trading|earn|bitcoin|jackpot|investment|cheap|movies|gist|sell/i;
let opened = false;
function openHero() {
  if (opened) return; opened = true;
  const wall = new Wall(document.getElementById("hero-wall"), { rows: innerWidth < 700 ? 8 : 6, size: 1 });
  const items = [...HERO, ...HERO.slice().reverse()].map((title, i) => ({ id: `h${i}`, title, spam: HERO_SPAM.test(title) }));
  wall.fill(items);
  if (calm) return;
  wall.box.addEventListener("click", (e) => {
    const name = [...wall.names.values()].find((n) => n.el === e.target);
    if (name) { name.item.gone = true; wall.leave(name.item.id); }
  });
  const go = [...wall.names.values()].filter((n) => n.item.spam);
  go.forEach((n, i) => setTimeout(() => { n.item.gone = true; wall.leave(n.item.id); }, 1100 + i * 130));
}

/* Headings arrive crushed and open out. Cards open downwards. */
const arriving = calm ? null : new IntersectionObserver((list) => list.forEach((e) => {
  if (e.isIntersecting) { e.target.classList.add("seen"); arriving.unobserve(e.target); }
}), { rootMargin: "0px 0px -10% 0px" });
document.querySelectorAll("[data-reveal]").forEach((n) => (arriving ? arriving.observe(n) : n.classList.add("seen")));

/* The cursor is a small chat bubble. It takes the colour of what a press would do. */
if (mouse && !calm) {
  const root = document.documentElement, bubble = document.createElement("i");
  bubble.className = "cursor"; bubble.setAttribute("aria-hidden", "true"); document.body.append(bubble);
  let x = 0, y = 0, tx = 0, ty = 0, awake = false, last = 0, magnet = null, card = null;
  const follow = (now) => {
    const part = 1 - Math.exp(-30 * Math.min(now - last, 100) / 1000); last = now;
    x += (tx - x) * part; y += (ty - y) * part;
    bubble.style.transform = `translate(${x}px, ${y}px)`;
    if (Math.abs(tx - x) + Math.abs(ty - y) > 0.2) requestAnimationFrame(follow); else awake = false;
  };
  const free = (node, ...names) => node && names.forEach((n) => node.style.removeProperty(n));
  addEventListener("pointermove", (e) => {
    if (e.pointerType === "touch") return;
    const at = e.target.closest ? e.target : document.body;
    tx = e.clientX; ty = e.clientY;
    if (!root.classList.contains("has-cursor")) { x = tx; y = ty; root.classList.add("has-cursor"); }
    const press = at.closest("a, button, label, #hero-wall span");
    bubble.dataset.over = at.closest("input, textarea") ? "text" : press ? press.dataset.move || (press.tagName === "SPAN" ? "leave" : "press") : "";
    if (!awake) { awake = true; last = performance.now(); requestAnimationFrame(follow); }
    root.style.setProperty("--px", `${tx}px`); root.style.setProperty("--py", `${ty}px`);

    // Magnetic buttons lean towards the cursor
    let near = null, closest = Infinity;
    document.querySelectorAll("[data-magnet]").forEach((node) => {
      const r = node.getBoundingClientRect(), reach = 34;
      if (!r.width || tx < r.left - reach || tx > r.right + reach || ty < r.top - reach || ty > r.bottom + reach) return;
      const away = Math.hypot(tx - r.left - r.width / 2, ty - r.top - r.height / 2);
      if (away < closest) { near = node; closest = away; }
    });
    if (magnet !== near) free(magnet, "--mx", "--my");
    magnet = near;
    if (near) {
      const r = near.getBoundingClientRect(), mx = parseFloat(near.style.getPropertyValue("--mx")) || 0, my = parseFloat(near.style.getPropertyValue("--my")) || 0;
      near.style.setProperty("--mx", `${clamp((tx - (r.left - mx + r.width / 2)) * 0.25, -22, 22)}px`);
      near.style.setProperty("--my", `${clamp((ty - (r.top - my + r.height / 2)) * 0.35, -14, 14)}px`);
    }
    // Cards tilt
    const over = at.closest("[data-tilt]");
    if (card !== over) free(card, "--rx", "--ry");
    card = over;
    if (over) {
      const r = over.parentElement.getBoundingClientRect();
      over.style.setProperty("--ry", `${((tx - r.left) / r.width - 0.5) * 14}deg`);
      over.style.setProperty("--rx", `${(0.5 - (ty - r.top) / r.height) * 12}deg`);
    }
  }, { passive: true });
  addEventListener("pointerdown", () => root.classList.add("down"));
  addEventListener("pointerup", () => root.classList.remove("down"));
  document.addEventListener("mouseleave", () => root.classList.remove("has-cursor"));
}

/* Back to top, with how far down you are drawn around it */
const up = document.getElementById("up");
const scrolled = () => {
  const far = document.documentElement.scrollHeight - innerHeight;
  up.classList.toggle("show", scrollY > 500); up.style.setProperty("--read", far > 0 ? scrollY / far : 0);
  document.documentElement.classList.toggle("moved", scrollY > 12);
};
addEventListener("scroll", scrolled, { passive: true });
up.addEventListener("click", () => { scrollTo({ top: 0 }); document.querySelector(".logo").focus({ preventScroll: true }); });

/* Dropdown menus */
const closeMenus = (except) => document.querySelectorAll(".group.open").forEach((g) => {
  if (g !== except) { g.classList.remove("open"); g.firstElementChild.setAttribute("aria-expanded", "false"); }
});
document.addEventListener("click", (e) => {
  const button = e.target.closest(".group > button"), group = button && button.parentElement;
  closeMenus(group);
  if (group) button.setAttribute("aria-expanded", String(group.classList.toggle("open")));
});
document.addEventListener("keydown", (e) => {
  const open = document.querySelector(".group.open");
  if (e.key === "Escape" && open) { closeMenus(); open.firstElementChild.focus(); }
});
document.addEventListener("focusin", (e) => closeMenus(e.target.closest(".group")));
