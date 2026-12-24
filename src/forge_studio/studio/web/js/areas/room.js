// The workshop: the agents as embers that walk to their place and work there while a run goes on.

import { VENDORS, members, nameOf, readyOnes, tint } from "../agents.js";
import { follow, roleInWords, subject } from "../chat.js";
import { fill, h } from "../dom.js";
import { number, short, t } from "../i18n.js";
import { HIGH, WIDE, ember, portrait, still } from "../sprites.js";
import { get } from "../api.js";

const [W, H] = [264, 168];
// where one stands and works, and which way one looks
const PLACES = {
  builder: [[122, 92], [152, 92], [92, 92]],
  planner: [[34, 74], [58, 74], [34, 116]],
  reviewer: [[206, 74], [226, 74], [206, 116]],
  rest: [[84, 132], [112, 136], [140, 132], [168, 136], [62, 134], [190, 134], [40, 136], [212, 136]],
};
const SPEED = 26; // pixels a second

export class Area {
  constructor(app, root) {
    this.app = app;
    this.messages = [];
    this.people = new Map();
    root.className = "room";
    root.append(
      h("header", { class: "room-top" }, h("div", {}, h("h1", {}, t("Agents’ workshop")), this.line = h("p", { class: "dim" })),
        this.teamSwitch = h("div"), h("button", { class: "button", onclick: () => app.go("home") }, t("Open the conversation"))),
      this.scene = h("div", { class: "room-scene" }, this.canvas = h("canvas", { role: "img", "aria-label": t("The agents at work in their workshop") }), this.labels = h("div", { class: "room-labels" })),
      this.panel = h("aside", { class: "room-panel" }));
    this.back = backdrop();
    new ResizeObserver(() => this.size()).observe(this.scene);
  }

  show() {
    this.shown = true;
    this.size();
    this.follow();
    this.last = performance.now();
    this.tick(this.last);
  }

  hide() {
    this.shown = false;
  }

  /** Watches the conversation of the run, also when another one is open. */
  async follow() {
    const { run } = this.app.state;
    const id = run?.conversation ?? this.app.chat.id;
    if (id !== this.id) {
      this.id = id;
      this.messages = [];
      this.waiting = [];
      const found = id && await this.app.attempt(() => get(`/api/conversations/${id}`));
      if (this.id !== id) return;
      this.messages = found?.messages ?? [];
      for (const event of this.waiting) if (event.seq > (found?.seq ?? 0)) follow(this.messages, event);
      this.waiting = null;
    }
    this.draw();
  }

  take(event) {
    if (["run", "conversation_deleted"].includes(event.kind)) return void (this.shown && this.follow());
    if (["accounts", "preferences"].includes(event.kind)) return void (this.shown && this.draw());
    if (event.kind === "message" && event.conversation !== this.id) return;
    if (this.waiting) return void this.waiting.push(event);
    if (follow(this.messages, event) && event.kind !== "text" && this.shown) this.draw();
  }

  // --- who does what ---

  get turns() {
    let from = this.messages.length;
    while (from > 0 && this.messages[from - 1].author !== "you") from--;
    return this.messages.slice(from);
  }

  crew() {
    const { run, preferences, accounts } = this.app.state;
    const { turns } = this;
    const live = run && run.conversation === this.id;
    const all = live ? members(run.to, this.app.state) : [...new Set([...turns.map((m) => m.author), ...readyOnes(accounts)])];
    const shown = all.length ? all : Object.keys(VENDORS);
    return shown.slice(0, 8).map((agent) => {
      const message = turns.filter((m) => m.author === agent).at(-1);
      const working = live && message?.status === "working";
      const part = working ? message.parts.findLast((p) => p.kind === "action") : null;
      const asking = working && message.parts.some((p) => p.state === "waiting");
      const role = message?.role ?? (preferences.team.planner === agent ? "planner" : preferences.team.reviewer === agent ? "reviewer" : "builder");
      const busy = part && (part.state === "running" || part.state === "waiting");
      const words = asking ? t("waits for you") : busy ? t(part.title) : working ? (roleInWords(message) ?? t("Thinking…")) : live ? t("waits for its turn") : t("rests");
      return { agent, message, working, asking, role, words, part };
    });
  }

  draw() {
    const { run, preferences } = this.app.state;
    const crew = this.crew();
    const live = run && run.conversation === this.id;
    this.line.textContent = live ? t("A run is going on.") : t("Nobody is working. Send a message and watch them here.");
    fill(this.teamSwitch, h("label", { class: "switch" }, h("input", { type: "checkbox", checked: this.app.composer.to === "team", disabled: Boolean(run), onchange: (e) => { this.app.composer.chosen = e.target.checked ? "team" : crew[0]?.agent ?? "claude"; this.app.composer.draw(); } }), h("span", {}, t("Work as a team"))));
    this.arrange(crew);
    const { turns } = this;
    const busy = crew.filter((c) => c.working).length;
    const ask = this.messages.findLast((m) => m.author === "you")?.parts.find((p) => p.kind === "text")?.text;
    const recent = turns.flatMap((m) => m.parts.filter((p) => p.kind === "action").map((p) => ({ ...p, author: m.author }))).slice(-14).reverse();
    const used = turns.reduce((sum, m) => sum + (m.usage?.input_tokens ?? 0) + (m.usage?.output_tokens ?? 0), 0);
    fill(this.panel,
      h("h2", {}, t("Team"), h("span", { class: "size" }, busy ? t("{n} working", { n: busy }) : t("all rest"))),
      h("ul", { class: "crew" }, crew.map((c) => h("li", { class: c.working ? "working" : "" }, portrait(c.agent), h("div", {}, h("b", {}, nameOf(c.agent)), h("p", {}, c.words)),
        h("span", { class: "size" }, { planner: t("Plans"), builder: t("Builds"), reviewer: t("Reviews"), tester: t("Tests"), lead: t("Leads") }[c.role])))),
      ...(ask ? [h("h3", {}, t("Task")), h("p", { class: "task" }, ask)] : []),
      h("dl", {}, crew.filter((c) => c.message?.model).map((c) => [h("dt", {}, t("Model of {name}", { name: nameOf(c.agent) })), h("dd", {}, c.message.model)]).flat(),
        h("dt", {}, t("Tokens")), h("dd", {}, short(used)), h("dt", {}, t("Rounds")), h("dd", {}, String(preferences.team.rounds))),
      h("h3", {}, t("Recent activity")),
      recent.length ? h("ul", { class: "recent" }, recent.map((p) => h("li", { class: p.state }, h("i", { class: `dot ${tint(p.author)}` }), h("div", {}, h("b", {}, t(p.title)), h("p", {}, subject(p) ?? "")), h("span", { class: "size" }, p.ms !== null && p.ms !== undefined ? `${number(p.ms)} ms` : ""))))
        : h("p", { class: "dim" }, t("What they do is listed here.")));
  }

  /** Give everybody a place; they walk there by themselves. */
  arrange(crew) {
    const taken = { planner: 0, builder: 0, reviewer: 0, rest: 0 };
    const now = new Set(crew.map((c) => c.agent));
    for (const agent of this.people.keys()) if (!now.has(agent)) { this.people.get(agent).label.remove(); this.people.delete(agent); }
    crew.forEach((c, i) => {
      const place = { lead: "planner", tester: "reviewer" }[c.role] ?? c.role;
      const kind = c.working ? (place in taken ? place : "builder") : "rest";
      const [x, y] = PLACES[kind][taken[kind]++ % PLACES[kind].length];
      let one = this.people.get(c.agent);
      if (!one) {
        one = { x, y, beat: i * 3, label: h("div", { class: "room-label" }) };
        this.people.set(c.agent, one);
        this.labels.append(one.label);
      }
      Object.assign(one, { to: [x, y], kind, ...c });
      one.label.className = `room-label ${tint(c.agent)}${c.asking ? " asking" : ""}${c.working ? " busy" : ""}`;
      fill(one.label, h("b", {}, nameOf(c.agent)), h("span", {}, c.words));
    });
  }

  // --- the picture ---

  size() {
    const { clientWidth: w, clientHeight: hgt } = this.scene;
    if (!w || !hgt) return;
    this.zoom = Math.min(w / W, hgt / H);
    const by = Math.min(devicePixelRatio, 2);
    this.sharp = Math.max(1, Math.round(this.zoom * by));
    Object.assign(this.canvas, { width: W * this.sharp, height: H * this.sharp });
    this.canvas.style.width = `${W * this.zoom}px`;
    this.canvas.style.height = `${H * this.zoom}px`;
    this.left = (w - W * this.zoom) / 2;
    this.top = (hgt - H * this.zoom) / 2;
    this.paint(performance.now());
  }

  tick(now) {
    if (!this.shown) return;
    if (now - this.last > 60) {
      const passed = Math.min((now - this.last) / 1000, 0.2);
      this.last = now;
      for (const one of this.people.values()) {
        const [dx, dy] = [one.to[0] - one.x, one.to[1] - one.y];
        const far = Math.hypot(dx, dy);
        one.walks = far > 0.8 && !still();
        if (one.walks) { one.x += (dx / far) * Math.min(SPEED * passed * 1.6, far); one.y += (dy / far) * Math.min(SPEED * passed * 1.6, far); one.left = dx < 0; } else [one.x, one.y] = one.to;
      }
      this.paint(now);
    }
    requestAnimationFrame((n) => this.tick(n));
  }

  paint(now) {
    const ctx = this.canvas.getContext("2d");
    ctx.imageSmoothingEnabled = false;
    ctx.setTransform(this.sharp, 0, 0, this.sharp, 0, 0);
    ctx.drawImage(this.back, 0, 0);
    const beat = still() ? 0 : Math.floor(now / 140);
    furnace(ctx, beat, [...this.people.values()].some((p) => p.working));
    const things = [
      { y: 66 + 18, draw: () => draftingTable(ctx) }, { y: 84 + 17, draw: () => anvil(ctx) }, { y: 84, draw: () => bench(ctx, beat) },
      ...[...this.people.entries()].map(([agent, one]) => ({ y: one.y + HIGH, draw: () => this.person(ctx, agent, one, beat) })),
    ].sort((a, b) => a.y - b.y);
    for (const thing of things) thing.draw();
    for (const one of this.people.values()) {
      const x = this.left + (one.x + WIDE / 2) * this.zoom;
      const y = this.top + (one.y - 2) * this.zoom;
      one.label.style.transform = `translate(${Math.round(x)}px, ${Math.round(y)}px) translate(-50%, -100%)`;
    }
  }

  person(ctx, agent, one, beat) {
    const b = beat + one.beat * 5;
    const at = [Math.round(one.x), Math.round(one.y)];
    ctx.fillStyle = "rgb(0 0 0 / .35)";
    ctx.fillRect(at[0] + 3, at[1] + HIGH - 1, 10, 2);
    const hammering = one.kind === "builder" && one.working && !one.walks && !one.asking;
    const up = Math.floor(b / 3) % 2 === 0;
    ember(ctx, ...at, agent, {
      flame: Math.floor(b / 2), step: one.walks ? 1 + (b % 2) : 0, flip: one.walks ? one.left : one.kind === "reviewer",
      mood: one.asking ? "idle" : b % 31 === 7 ? "blink" : "idle",
      tool: one.walks ? null : one.kind === "builder" ? (hammering ? (up ? "up" : "down") : "up") : one.kind === "planner" ? "pencil" : one.kind === "reviewer" ? "glass" : null,
    });
    if (hammering && !up) {
      for (let i = 0; i < 6; i++) {
        ctx.fillStyle = ["#fff1c9", "#f0c66a", "#f0907a"][i % 3];
        ctx.fillRect(at[0] + 18 + ((b * 7 + i * 5) % 9), at[1] + 6 - ((b * 3 + i * 7) % 9), 1, 1);
      }
    }
    if (one.asking) {
      ctx.fillStyle = "#c09fd2";
      const lift = b % 6 < 3 ? 0 : 1;
      ctx.fillRect(at[0] + 7, at[1] - 7 - lift, 2, 4);
      ctx.fillRect(at[0] + 7, at[1] - 2 - lift, 2, 2);
    }
  }
}

// --- the workshop itself, drawn once ---

function backdrop() {
  const canvas = document.createElement("canvas");
  Object.assign(canvas, { width: W, height: H });
  const ctx = canvas.getContext("2d");
  const box = (colour, x, y, w, hgt) => { ctx.fillStyle = colour; ctx.fillRect(x, y, w, hgt); };
  // the wall
  box("#1c1a22", 0, 0, W, 58);
  for (let y = 0; y < 52; y += 8) for (let x = (y / 8) % 2 ? -8 : 0; x < W; x += 16) {
    box((x * 7 + y * 13) % 5 === 0 ? "#2b2733" : "#25222c", x + 1, y + 1, 15, 7);
  }
  box("#3a2c22", 0, 50, W, 4);
  box("#241b16", 0, 54, W, 3);
  // the floor of planks
  for (let y = 57; y < H; y += 9) {
    box((y / 9) % 2 < 1 ? "#33271f" : "#2f241d", 0, y, W, 8);
    box("#211914", 0, y + 8, W, 1);
    for (let x = (y * 37) % 60; x < W; x += 60) box("#211914", x, y, 1, 8);
  }
  // light of the fire on the floor
  for (let i = 5; i > 0; i--) { ctx.fillStyle = `rgb(240 150 70 / ${0.028})`; ctx.beginPath(); ctx.ellipse(132, 66, i * 21, i * 11, 0, 0, 7); ctx.fill(); }
  // a window with the night
  box("#3a2c22", 20, 9, 36, 27); box("#0d1526", 22, 11, 32, 23);
  for (const [x, y] of [[26, 15], [34, 21], [44, 14], [49, 26], [30, 28], [40, 30]]) box("#cfe0ff", x, y, 1, 1);
  box("#e9ecf5", 45, 18, 4, 4); box("#0d1526", 47, 17, 3, 4); box("#3a2c22", 37, 11, 2, 23); box("#3a2c22", 22, 21, 32, 2); box("#4b392c", 18, 36, 40, 3);
  // tools on the wall
  box("#4b392c", 168, 12, 40, 2);
  [[172, 8, "#c9ced6"], [180, 11, "#8d939d"], [188, 7, "#c9ced6"], [196, 13, "#8d939d"], [203, 9, "#c9ced6"]].forEach(([x, long, c], i) => { box("#7a5a3c", x, 14, 1, 6 + long); box(c, x - 1 - (i % 2), 14 + long, 3 + (i % 2) * 2, 4); });
  // a clock and a shelf with work that is done
  box("#4b392c", 226, 8, 13, 13); box("#e9e2d2", 228, 10, 9, 9); box("#24212a", 232, 11, 1, 4); box("#24212a", 232, 14, 3, 1);
  box("#4b392c", 218, 36, 36, 3);
  box("#c09fd2", 222, 30, 5, 6); box("#e8c878", 230, 28, 4, 8); box("#86b0e6", 238, 31, 6, 5); box("#8fcf9d", 248, 29, 4, 7);
  // a rug where they rest
  box("#4d3a5c", 58, 142, 150, 18); box("#6a5080", 60, 144, 146, 14);
  for (let x = 64; x < 202; x += 10) { box("#8a6aa3", x, 150, 5, 2); box("#8a6aa3", x + 2, 148, 1, 6); }
  // plants and crates
  const plant = (x, y) => { box("#7a4a2b", x, y + 9, 8, 7); box("#5c3720", x, y + 14, 8, 2); box("#3f8a55", x + 1, y + 1, 6, 8); box("#5aa86f", x - 2, y + 4, 4, 3); box("#5aa86f", x + 6, y + 2, 4, 3); box("#2f6b41", x + 3, y - 3, 3, 5); };
  plant(8, 44); plant(246, 138); plant(6, 140);
  const crate = (x, y) => { box("#6e4c2f", x, y, 15, 13); box("#8c643f", x + 1, y + 1, 13, 5); box("#7b5736", x + 1, y + 7, 13, 5); box("#4b3420", x, y + 6, 15, 1); };
  crate(86, 46); crate(80, 57); crate(234, 60);
  return canvas;
}

function furnace(ctx, beat, hot) {
  const box = (colour, x, y, w, hgt) => { ctx.fillStyle = colour; ctx.fillRect(x, y, w, hgt); };
  box("#3b3742", 120, 0, 24, 18); box("#2d2a34", 120, 0, 4, 18);
  box("#4a4552", 112, 18, 40, 44); box("#3b3742", 112, 18, 40, 4); box("#2d2a34", 112, 22, 4, 40);
  for (let y = 26; y < 60; y += 8) box("#3b3742", 116, y, 36, 1);
  box("#17131a", 120, 32, 24, 24); box("#5d5766", 118, 30, 28, 2);
  const flames = [["#8c2f2a", 0], ["#d8502f", 3], ["#f0a24a", 7], ["#ffe6a3", 11]];
  for (const [colour, inside] of flames) for (let x = 0; x < 20 - inside; x += 2) {
    const wave = Math.sin(x * 1.7 + beat * 1.1 + inside) + Math.sin(x * 0.9 - beat * 0.8);
    const high = Math.max(2, (hot ? 15 : 9) - inside * 0.9 - Math.abs(x - (20 - inside) / 2) * 0.7 + wave * 1.8);
    box(colour, 122 + inside / 2 + x, Math.round(55 - high), 2, Math.round(high));
  }
  box("#5d5766", 110, 60, 44, 4);
}

function draftingTable(ctx) {
  const box = (colour, x, y, w, hgt) => { ctx.fillStyle = colour; ctx.fillRect(x, y, w, hgt); };
  box("#4b3420", 30, 92, 3, 12); box("#4b3420", 73, 92, 3, 12);
  box("#8c643f", 26, 84, 54, 8); box("#6e4c2f", 26, 91, 54, 3);
  box("#2f4f8f", 31, 82, 22, 8); box("#cfe0ff", 34, 84, 8, 1); box("#cfe0ff", 34, 84, 1, 4); box("#cfe0ff", 42, 84, 1, 4); box("#cfe0ff", 34, 87, 9, 1); box("#cfe0ff", 46, 85, 4, 1);
  box("#e9e2d2", 57, 83, 9, 6); box("#9d9da8", 59, 85, 5, 1); box("#9d9da8", 59, 87, 4, 1);
  box("#e8c878", 71, 79, 4, 5); box("#4a4a55", 72, 84, 2, 1);
}

function anvil(ctx) {
  const box = (colour, x, y, w, hgt) => { ctx.fillStyle = colour; ctx.fillRect(x, y, w, hgt); };
  for (const x of [139, 109]) {
    box("#4b3420", x + 1, 106, 12, 6); box("#6e4c2f", x + 1, 106, 12, 2);
    box("#767d89", x - 2, 98, 18, 3); box("#9aa1ad", x - 2, 98, 18, 1); box("#5a606b", x + 3, 101, 8, 3); box("#5a606b", x + 1, 104, 12, 2);
    box("#f0a24a", x + 3, 97, 8, 1);
  }
}

function bench(ctx, beat) {
  const box = (colour, x, y, w, hgt) => { ctx.fillStyle = colour; ctx.fillRect(x, y, w, hgt); };
  box("#4b3420", 198, 92, 3, 12); box("#4b3420", 243, 92, 3, 12);
  box("#8c643f", 194, 84, 56, 8); box("#6e4c2f", 194, 91, 56, 3);
  box("#24212a", 214, 72, 20, 13); box("#0f1a24", 215, 73, 18, 10); // a screen with the object going round
  const turn = Math.floor(beat / 3) % 4;
  box("#8fd3ff", 220 + (turn % 2), 75, 7 - turn, 6); box("#4a8fc0", 226 - (turn > 1 ? 1 : 0), 75, 2 + turn, 6);
  box("#5d5766", 221, 85, 6, 1); box("#c9ced6", 199, 82, 7, 2); box("#8fcf9d", 240, 80, 4, 4);
}

