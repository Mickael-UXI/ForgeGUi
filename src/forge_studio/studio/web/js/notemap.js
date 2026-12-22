// The map of notes: folders lie around the middle, notes near their folder, links pull them together.

import { fill, h, icon } from "./dom.js";
import { t } from "./i18n.js";
import { still } from "./sprites.js";
import { ink, seen } from "./themes.js";

const HUES = ["#e8c878", "#c09fd2", "#86b0e6", "#f0a48f", "#8fcf9d", "#d7d7de", "#7fd0d6", "#dda0c0"];
// A brain in the colours of hot iron: hand drawn, two halves, 24 x 17.
const BRAIN = [
  "......oooo....oooo......", "....ooaaaao..oaabboo....", "...oaabbaaaooaabbbaao...", "..oabbaaccaoaaccbbbaao..", ".oabbaaccaaoabbccaabbao.", ".oabaacaabboabbaaccabbo.",
  "oaabbaaabbaoaccaaabbaaao", "oabbbccaaaaoaaaccaabbbao", "oabaacccaabobbaaaccaabao", "oaaabbaaabbobbbaaaabbaao", ".oabbbaaccaoaabbccaabao.", ".oaabbaccaaoaaabbccaaao.",
  "..ooaaaaabboabbaaaaaoo..", "....oooaabbobbaaooo.....", ".......ooaaoaaoo........", ".........ooooo..........", "...........oo...........",
];
const INK = { o: "#5c2a1a", a: "#e8864f", b: "#f7b977", c: "#c4552f" };

export class NoteMap {
  constructor(on) {
    this.on = on;
    this.notes = [];
    this.links = [];
    this.zoom = 1;
    this.at = [0, 0];
    this.canvas = h("canvas", { role: "img", "aria-label": t("Map of the notes") });
    const by = (factor) => () => { this.near(factor); };
    this.el = h("div", { class: "note-map" }, this.canvas, this.tip = h("div", { class: "note-tip", hidden: true }),
      h("div", { class: "map-tools" }, h("button", { class: "quiet square", "aria-label": t("Closer"), onclick: by(1.3) }, icon("plus")), h("button", { class: "quiet square", "aria-label": t("Farther"), onclick: by(1 / 1.3) }, h("b", {}, "–")), h("button", { class: "quiet square", title: t("Show everything"), "aria-label": t("Show everything"), onclick: () => this.fit() }, icon("frame"))));
    this.canvas.addEventListener("pointerdown", (event) => this.down(event));
    this.canvas.addEventListener("pointermove", (event) => { if (!event.buttons) this.hover(event); });
    this.canvas.addEventListener("pointerleave", () => this.hover(null));
    this.canvas.addEventListener("wheel", (event) => { event.preventDefault(); this.near(Math.exp(-event.deltaY * 0.0015), event); }, { passive: false });
    new ResizeObserver(() => { this.dirty = true; if (!this.placed) this.fit(); }).observe(this.el);
  }

  fill({ notes, links }) {
    const old = new Map(this.notes.map((n) => [n.path, n]));
    const folders = [...new Set(notes.map((n) => n.folder))].sort();
    const many = Map.groupBy(notes, (n) => n.folder);
    const ring = 170 + Math.sqrt(notes.length) * 13;
    this.groups = folders.map((folder, i) => {
      const angle = -Math.PI / 2 + ((i + 0.5) / folders.length) * Math.PI * 2;
      return { folder, name: folder || t("Without a folder"), count: many.get(folder).length, colour: seen(HUES[i % HUES.length]), x: Math.cos(angle) * ring * 1.25, y: Math.sin(angle) * ring * 0.85 };
    });
    const group = new Map(this.groups.map((g) => [g.folder, g]));
    this.notes = notes.map((n, i) => {
      const g = group.get(n.folder);
      const before = old.get(n.path);
      const turn = i * 2.4;
      const far = 12 * Math.sqrt(i % Math.max(g.count, 1));
      return { ...n, group: g, x: before?.x ?? g.x + Math.cos(turn) * far, y: before?.y ?? g.y + Math.sin(turn) * far, vx: 0, vy: 0, ties: 0 };
    });
    const known = new Map(this.notes.map((n) => [n.path, n]));
    this.links = links.map(([a, b]) => [known.get(a), known.get(b)]).filter(([a, b]) => a && b);
    for (const [a, b] of this.links) { a.ties++; b.ties++; }
    for (const n of this.notes) n.size = 2.6 + Math.min(Math.sqrt(n.ties) * 1.5, 7);
    this.heat = old.size ? 0.3 : 1;
    if (!old.size) {
      for (let i = 0; i < 120; i++) this.step(); // most of it is settled before one looks
      this.placed = false;
      this.fit();
    }
    this.dirty = true;
  }

  mark(path) {
    this.now = this.notes.find((n) => n.path === path) ?? null;
    this.dirty = true;
  }

  only(paths) {
    this.shown = paths;
    this.dirty = true;
  }

  wake() {
    if (this.awake) return;
    this.awake = true;
    this.dirty = true;
    const tick = () => {
      if (!this.awake) return;
      if (this.heat > 0.02) {
        if (still()) for (let i = 0; i < 60; i++) this.step();
        else this.step();
        this.dirty = true;
      }
      if (this.dirty) this.draw();
      requestAnimationFrame(tick);
    };
    tick();
  }

  sleep() {
    this.awake = false;
  }

  // --- where things are ---

  /** Notes push those close by away, links pull, and folders keep theirs together. */
  step() {
    const { notes, links, heat } = this;
    if (!notes.length || heat <= 0.02) return;
    const cell = 34;
    const grid = new Map();
    for (const n of notes) {
      const key = `${Math.floor(n.x / cell)},${Math.floor(n.y / cell)}`;
      if (!grid.has(key)) grid.set(key, []);
      grid.get(key).push(n);
    }
    for (const n of notes) {
      const [cx, cy] = [Math.floor(n.x / cell), Math.floor(n.y / cell)];
      for (let i = -1; i < 2; i++) for (let j = -1; j < 2; j++) for (const o of grid.get(`${cx + i},${cy + j}`) ?? []) {
        if (o === n) continue;
        const [dx, dy] = [n.x - o.x || 0.1, n.y - o.y || 0.1];
        const far = Math.hypot(dx, dy);
        if (far > cell) continue;
        const push = ((cell - far) / far) * 0.3;
        n.vx += dx * push;
        n.vy += dy * push;
      }
      n.vx += (n.group.x - n.x) * 0.05;
      n.vy += (n.group.y - n.y) * 0.05;
      const middle = Math.hypot(n.x, n.y);
      if (middle < 110) { n.vx += (n.x / (middle || 1)) * 3; n.vy += (n.y / (middle || 1)) * 3; }
    }
    for (const [a, b] of links) {
      const [dx, dy] = [b.x - a.x, b.y - a.y];
      const pull = Math.max(Math.hypot(dx, dy) - 60, 0) * (a.group === b.group ? 0.0002 : 0.00003);
      a.vx += dx * pull; a.vy += dy * pull; b.vx -= dx * pull; b.vy -= dy * pull;
    }
    for (const n of notes) {
      if (n === this.held) { n.vx = n.vy = 0; continue; }
      const fast = Math.hypot(n.vx, n.vy);
      const most = Math.min(1, 12 / (fast || 1)) * heat;
      n.x += n.vx * most;
      n.y += n.vy * most;
      n.vx *= 0.62;
      n.vy *= 0.62;
    }
    this.heat *= 0.985;
  }

  fit() {
    const { clientWidth: w, clientHeight: hgt } = this.el;
    if (!w || !hgt || !this.notes.length) return;
    const wide = Math.max(...this.notes.map((n) => Math.abs(n.x)), 160) + 70;
    const high = Math.max(...this.notes.map((n) => Math.abs(n.y)), 120) + 60;
    this.zoom = Math.min(w / 2 / wide, hgt / 2 / high, 2);
    this.at = [0, 0];
    this.placed = true;
    this.dirty = true;
  }

  near(factor, event) {
    const zoom = Math.min(Math.max(this.zoom * factor, 0.12), 5);
    const [x, y] = event ? this.place(event) : this.at.map((v) => -v / this.zoom);
    this.at[0] += x * (this.zoom - zoom);
    this.at[1] += y * (this.zoom - zoom);
    this.zoom = zoom;
    this.dirty = true;
  }

  place(event) {
    const { left, top, width, height } = this.canvas.getBoundingClientRect();
    return [(event.clientX - left - width / 2 - this.at[0]) / this.zoom, (event.clientY - top - height / 2 - this.at[1]) / this.zoom];
  }

  under(event) {
    const [x, y] = this.place(event);
    let best = null;
    let close = 10 / this.zoom;
    for (const n of this.notes) {
      const far = Math.hypot(n.x - x, n.y - y) - n.size;
      if (far < close) [best, close] = [n, far];
    }
    return best;
  }

  hover(event) {
    const over = event && this.under(event);
    if (over !== this.over) { this.over = over; this.dirty = true; }
    this.canvas.style.cursor = over ? "pointer" : "grab";
    this.tip.hidden = !over;
    if (!over) return;
    fill(this.tip, h("b", {}, over.title), h("span", {}, over.tags.map((tag) => `#${tag}`).join(" ") || over.group.name));
    const box = this.el.getBoundingClientRect();
    this.tip.style.transform = `translate(${event.clientX - box.left + 14}px, ${event.clientY - box.top + 14}px)`;
  }

  down(event) {
    const note = this.under(event);
    const from = [event.clientX, event.clientY];
    const start = [...this.at];
    let moved = false;
    this.canvas.setPointerCapture(event.pointerId);
    const move = (e) => {
      if (!moved && Math.hypot(e.clientX - from[0], e.clientY - from[1]) < 4) return;
      moved = true;
      if (note) {
        this.held = note;
        [note.x, note.y] = this.place(e);
        this.heat = Math.max(this.heat, 0.4);
      } else this.at = [start[0] + e.clientX - from[0], start[1] + e.clientY - from[1]];
      this.dirty = true;
    };
    this.canvas.addEventListener("pointermove", move);
    this.canvas.addEventListener("pointerup", () => {
      this.canvas.removeEventListener("pointermove", move);
      this.held = null;
      if (!moved && note) this.on.pick(note.path);
    }, { once: true });
  }

  // --- drawing ---

  draw() {
    this.dirty = false;
    const { clientWidth: w, clientHeight: hgt } = this.el;
    if (!w || !hgt) return;
    const by = Math.min(devicePixelRatio, 2);
    if (this.canvas.width !== Math.round(w * by) || this.canvas.height !== Math.round(hgt * by)) Object.assign(this.canvas, { width: Math.round(w * by), height: Math.round(hgt * by) });
    const ctx = this.canvas.getContext("2d");
    ctx.setTransform(by, 0, 0, by, 0, 0);
    ctx.clearRect(0, 0, w, hgt);
    ctx.translate(w / 2 + this.at[0], hgt / 2 + this.at[1]);
    ctx.scale(this.zoom, this.zoom);
    const focus = this.over ?? this.now;
    const near = new Set(focus ? [focus] : []);
    if (focus) for (const [a, b] of this.links) { if (a === focus) near.add(b); if (b === focus) near.add(a); }
    const dim = (n) => (this.shown && !this.shown.has(n.path)) || (focus && !near.has(n));
    // folders hang on the middle
    ctx.lineWidth = 1 / this.zoom;
    for (const g of this.groups ?? []) {
      ctx.strokeStyle = `${g.colour}38`;
      ctx.beginPath();
      ctx.moveTo(0, 0);
      ctx.bezierCurveTo(g.x * 0.5, 0, g.x * 0.6, g.y, g.x, g.y);
      ctx.stroke();
    }
    for (const [a, b] of this.links) {
      const lit = focus && (a === focus || b === focus);
      ctx.strokeStyle = lit ? "rgb(255 255 255 / .6)" : dim(a) || dim(b) ? "rgb(255 255 255 / .04)" : "rgb(255 255 255 / .13)";
      ctx.beginPath();
      ctx.moveTo(a.x, a.y);
      ctx.lineTo(b.x, b.y);
      ctx.stroke();
    }
    const glow = ctx.createRadialGradient(0, 0, 10, 0, 0, 130);
    glow.addColorStop(0, "rgb(232 134 79 / .2)");
    glow.addColorStop(1, "rgb(232 134 79 / 0)");
    ctx.fillStyle = glow;
    ctx.fillRect(-130, -130, 260, 260);
    BRAIN.forEach((row, y) => [...row].forEach((c, x) => {
      if (!INK[c]) return;
      ctx.fillStyle = INK[c];
      ctx.fillRect((x - 12) * 4, (y - 8.5) * 4, 4.15, 4.15);
    }));
    for (const n of this.notes) {
      ctx.globalAlpha = dim(n) ? 0.16 : 1;
      ctx.fillStyle = n.group.colour;
      ctx.beginPath();
      ctx.arc(n.x, n.y, n.size, 0, 7);
      ctx.fill();
      if (n === this.now) {
        ctx.lineWidth = 2 / this.zoom;
        ctx.strokeStyle = ink("chalk");
        ctx.beginPath();
        ctx.arc(n.x, n.y, n.size + 4 / this.zoom, 0, 7);
        ctx.stroke();
      }
    }
    ctx.globalAlpha = 1;
    for (const g of this.groups ?? []) g.top = Infinity;
    for (const n of this.notes) n.group.top = Math.min(n.group.top, n.y - n.size);
    // names, always the same size on the screen
    const font = (px, weight = 450) => { ctx.font = `${weight} ${px / this.zoom}px Archivo, system-ui, sans-serif`; };
    ctx.textAlign = "center";
    font(11.5);
    for (const n of this.notes) {
      if (!(near.has(n) || (this.shown?.has(n.path) && this.shown.size < 30) || (this.zoom > 1.5 && !dim(n)) || (this.zoom > 0.75 && n.ties > 5 && !dim(n)))) continue;
      ctx.fillStyle = near.has(n) || this.shown?.has(n.path) ? ink("chalk") : ink("ash");
      ctx.fillText(n.title.length > 32 ? `${n.title.slice(0, 31)}…` : n.title, n.x, n.y + n.size + 13 / this.zoom);
    }
    for (const g of this.groups ?? []) {
      font(13, 600);
      const words = `${g.name}  ${g.count}`;
      const long = ctx.measureText(words).width + 18 / this.zoom;
      const high = 24 / this.zoom;
      const top = g.top - 16 / this.zoom - high;
      ctx.fillStyle = ink("pane-up");
      ctx.strokeStyle = `${g.colour}70`;
      ctx.lineWidth = 1 / this.zoom;
      ctx.beginPath();
      ctx.roundRect(g.x - long / 2, top, long, high, 7 / this.zoom);
      ctx.fill();
      ctx.stroke();
      ctx.fillStyle = g.colour;
      ctx.fillText(words, g.x, top + 16.5 / this.zoom);
    }
  }
}
