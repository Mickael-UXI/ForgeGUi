// 2D: a pixel editor with frames, and effect sheets (explosions, fire, magic) that play in place.

import { banner } from "../banners.js";
import { tool, tryOut } from "../api.js";
import { fill, h, icon, slider, toast } from "../dom.js";
import { plain, t } from "../i18n.js";
import { Library, addressOf } from "../library.js";

const EFFECTS = ["explosion", "fire", "smoke", "sparks", "magic", "heal", "slash", "portal", "lightning", "splash", "shockwave", "muzzle_flash"];
const SIZES = [8, 16, 24, 32, 48, 64];
const COLOURS = ["#0a0a0c", "#4a4a55", "#9d9da8", "#f1f1f3", "#7a4a2b", "#b9812f", "#e8c878", "#fff1c9", "#8c2f2a", "#d8502f", "#f0907a", "#c09fd2", "#6f4a9c", "#2f4f8f", "#86b0e6", "#8fcf9d", "#3f8a55", "#1f4d3a"];
const LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+-";
const TOOLS = [["pencil", "pencil", "Pencil (B)"], ["eraser", "eraser", "Eraser (E)"], ["fill", "fill", "Fill (F)"], ["pick", "drop", "Pick a colour (I)"]];

export class Area {
  constructor(app, root) {
    this.app = app;
    this.kind = "sprite";
    this.width = this.height = 16;
    this.frames = [this.empty()];
    this.at = 0;
    this.colour = "#e8c878";
    this.brush = "pencil";
    this.mirror = false;
    this.ghost = true;
    this.fps = 8;
    this.scale = 8;
    this.past = [];
    this.future = [];
    this.effect = { effect: "explosion", frames: 16, frame_px: 128, seed: 1 };
    root.className = "maker pixels";
    root.tabIndex = -1;
    this.library = new Library(app, ["sprite", "vfx"], { use: (file) => this.open(file), line: (file) => (file.info.frames ? t(file.info.frames === 1 ? "1 frame" : "{n} frames", { n: file.info.frames }) : "") });
    root.append(
      h("div", { class: "maker-side" }, banner("pixels", t("Sprites and effects")),
        h("div", { class: "switcher", role: "tablist" }, [["sprite", t("Pixel art")], ["vfx", t("Effects")]].map(([kind, words]) => h("button", { role: "tab", "data-kind": kind, onclick: () => this.turn(kind) }, words))),
        this.side = h("div", { class: "side-parts" }), this.library.el),
      h("div", { class: "maker-main" }, this.easel = h("div", { class: "easel" }, this.canvas = h("canvas", { "aria-label": t("Drawing") }), this.player = h("canvas", { class: "small-play", "aria-hidden": "true" })),
        this.strip = h("div", { class: "strip" }), this.bar = h("div", { class: "maker-bar" })));
    this.canvas.addEventListener("pointerdown", (event) => this.down(event));
    this.canvas.addEventListener("contextmenu", (event) => event.preventDefault());
    root.addEventListener("keydown", (event) => this.key(event));
    new ResizeObserver(() => this.draw()).observe(this.easel);
    this.turn("sprite");
    this.library.load();
  }

  show() {
    this.shown = true;
    this.draw();
    this.tick();
  }

  hide() {
    this.shown = false;
  }

  take(event) {
    if (event.kind === "media") this.library.load();
    else if (event.kind === "stage" && event.project?.slug !== this.slug) {
      this.slug = event.project?.slug;
      this.library.load();
    }
  }

  empty() {
    return Array(this.width * this.height).fill(null);
  }

  get pixels() {
    return this.frames[this.at];
  }

  // --- the panels ---

  turn(kind) {
    this.kind = kind;
    for (const button of this.side.parentElement.querySelectorAll("[data-kind]")) button.setAttribute("aria-selected", String(button.dataset.kind === kind));
    this.drawSide();
    this.drawBar();
    if (kind === "vfx") this.make();
    this.draw();
  }

  drawSide() {
    if (this.kind === "vfx") return this.drawEffects();
    const press = (on, title, picture, does) => h("button", { class: "quiet square", title, "aria-label": title, "aria-pressed": String(on), onclick: () => { does(); this.drawSide(); this.draw(); } }, icon(picture));
    const custom = h("input", { type: "color", value: this.colour, "aria-label": t("Another colour"), oninput: (e) => { this.colour = e.target.value; if (this.brush === "eraser" || this.brush === "pick") this.brush = "pencil"; }, onchange: () => this.drawSide() });
    const used = [...new Set(this.frames.flat().filter(Boolean))].filter((c) => !COLOURS.includes(c)).slice(0, 18);
    return fill(this.side,
      h("section", {}, h("div", { class: "tools-row" }, TOOLS.map(([name, picture, words]) => press(this.brush === name, t(words), picture, () => { this.brush = name; })), h("i", { class: "gap" }),
        press(this.mirror, t("Mirror while drawing (M)"), "mirror", () => { this.mirror = !this.mirror; }), h("button", { class: "quiet square", title: t("Undo"), "aria-label": t("Undo"), disabled: !this.past.length, onclick: () => this.undo() }, icon("undo")),
        h("button", { class: "quiet square", title: t("Do it again"), "aria-label": t("Do it again"), disabled: !this.future.length, onclick: () => this.undo(true) }, icon("redo")))),
      h("section", {}, h("div", { class: "swatches" }, [...COLOURS, ...used].map((c) => {
        const swatch = h("button", { title: c, "aria-label": c, "aria-pressed": String(c === this.colour), onclick: () => { this.colour = c; if (this.brush !== "fill") this.brush = "pencil"; this.drawSide(); } });
        swatch.style.background = c;
        return swatch;
      }), custom)),
      h("section", {}, h("label", { class: "field" }, h("span", {}, t("Size")), h("select", { onchange: (e) => this.resize(Number(e.target.value)) }, SIZES.map((n) => h("option", { value: String(n), selected: n === this.width && n === this.height }, `${n} × ${n}`)),
        !SIZES.includes(this.width) || this.width !== this.height ? h("option", { selected: true, value: "0" }, `${this.width} × ${this.height}`) : null)),
      slider(t("Frames per second"), { min: 1, max: 30, step: 1, value: this.fps, oninput: (v) => { this.fps = v; } }),
      h("label", { class: "switch" }, h("input", { type: "checkbox", checked: this.ghost, onchange: (e) => { this.ghost = e.target.checked; this.draw(); } }), h("span", {}, t("See the frame before through it")))));
  }

  drawEffects() {
    const about = this.effect;
    const change = (part) => { Object.assign(about, part); clearTimeout(this.wait); this.wait = setTimeout(() => this.make(), 200); };
    const colour = (field, words, index) => h("label", { class: "field" }, h("span", {}, words), h("input", { type: "color", value: about[field] ?? this.facts?.colors[index] ?? "#ffffff", oninput: (e) => change({ [field]: e.target.value }) }));
    fill(this.side,
      h("div", { class: "pads" }, EFFECTS.map((name) => h("button", { class: "pad", "aria-pressed": String(name === about.effect), onclick: () => { this.effect = { ...about, effect: name, color: undefined, second_color: undefined }; this.make().then(() => this.drawSide()); } }, plain(name)))),
      h("section", {}, h("div", { class: "row" }, colour("color", t("Main colour"), 0), colour("second_color", t("Second colour"), 1)),
        h("label", { class: "field" }, h("span", {}, t("Frames")), h("select", { onchange: (e) => change({ frames: Number(e.target.value) }) }, [4, 9, 16, 25, 36].map((n) => h("option", { value: String(n), selected: n === about.frames }, String(n))))),
        h("label", { class: "field" }, h("span", {}, t("Size of a frame")), h("select", { onchange: (e) => change({ frame_px: Number(e.target.value) }) }, [32, 64, 128, 256].map((n) => h("option", { value: String(n), selected: n === about.frame_px }, `${n} px`))))));
  }

  drawBar() {
    const sprite = this.kind === "sprite";
    this.name = h("input", { type: "text", maxlength: "60", value: this.title ?? "", placeholder: sprite ? t("Name of the sprite") : plain(this.effect.effect), "aria-label": t("Name of the file"), onkeydown: (e) => { e.stopPropagation(); if (e.key === "Enter") this.save(); } });
    fill(this.bar, ...[
      sprite ? h("button", { class: "button", onclick: () => this.fresh() }, icon("plus"), t("New drawing")) : h("button", { class: "button", onclick: () => { this.effect.seed = Math.floor(Math.random() * 1e6); this.make(); } }, icon("dice"), t("Another one")),
      h("div", { class: "push" }),
      sprite && h("select", { class: "narrow", "aria-label": t("Size of a pixel in the file"), title: t("Size of a pixel in the file"), onchange: (e) => { this.scale = Number(e.target.value); } }, [1, 2, 4, 8, 16].map((n) => h("option", { value: String(n), selected: n === this.scale }, `${n}×`))),
      this.name, h("button", { class: "button main", onclick: () => this.save() }, t("Save to the project"))].filter(Boolean));
    this.drawStrip();
  }

  drawStrip() {
    this.strip.hidden = this.kind !== "sprite";
    if (this.strip.hidden) return;
    fill(this.strip, ...this.frames.map((frame, i) => {
      const small = h("canvas", { width: this.width, height: this.height });
      paint(small.getContext("2d"), frame, this.width);
      return h("button", { class: "frame-pick", "aria-pressed": String(i === this.at), "aria-label": t("Frame {n}", { n: i + 1 }), onclick: () => { this.at = i; this.drawStrip(); this.draw(); } }, small, h("span", {}, String(i + 1)));
    }),
    h("button", { class: "quiet square", title: t("Add a frame like this one"), "aria-label": t("Add a frame like this one"), disabled: this.frames.length >= 32, onclick: () => { this.note(); this.frames.splice(this.at + 1, 0, [...this.pixels]); this.at++; this.changed(); } }, icon("copy")),
    h("button", { class: "quiet square", title: t("Add an empty frame"), "aria-label": t("Add an empty frame"), disabled: this.frames.length >= 32, onclick: () => { this.note(); this.frames.splice(this.at + 1, 0, this.empty()); this.at++; this.changed(); } }, icon("plus")),
    this.frames.length > 1 ? h("button", { class: "quiet square", title: t("Delete this frame"), "aria-label": t("Delete this frame"), onclick: () => { this.note(); this.frames.splice(this.at, 1); this.at = Math.min(this.at, this.frames.length - 1); this.changed(); } }, icon("trash")) : "");
  }

  // --- drawing by hand ---

  note() {
    this.past.push(JSON.stringify([this.width, this.height, this.frames, this.at]));
    if (this.past.length > 80) this.past.shift();
    this.future = [];
  }

  undo(again = false) {
    const [from, to] = again ? [this.future, this.past] : [this.past, this.future];
    if (!from.length) return;
    to.push(JSON.stringify([this.width, this.height, this.frames, this.at]));
    [this.width, this.height, this.frames, this.at] = JSON.parse(from.pop());
    this.changed();
  }

  changed() {
    this.drawStrip();
    this.drawSide();
    this.draw();
  }

  cell(event) {
    const { left, top, width, height } = this.canvas.getBoundingClientRect();
    return [Math.floor(((event.clientX - left) / width) * this.width), Math.floor(((event.clientY - top) / height) * this.height)];
  }

  down(event) {
    if (this.kind !== "sprite" || event.button > 2) return;
    event.preventDefault();
    this.canvas.closest("section").focus({ preventScroll: true });
    const erase = event.button === 2 || this.brush === "eraser";
    const [x, y] = this.cell(event);
    if (this.brush === "pick" && !erase) {
      this.colour = this.pixels[y * this.width + x] ?? this.colour;
      this.brush = "pencil";
      this.drawSide();
      return;
    }
    this.note();
    if (this.brush === "fill" && !erase) {
      this.flood(x, y);
      this.changed();
      return;
    }
    let last = [x, y];
    const stroke = (to) => {
      const far = Math.max(Math.abs(to[0] - last[0]), Math.abs(to[1] - last[1]), 1);
      for (let i = 0; i <= far; i++) this.dot(Math.round(last[0] + ((to[0] - last[0]) * i) / far), Math.round(last[1] + ((to[1] - last[1]) * i) / far), erase ? null : this.colour);
      last = to;
      this.draw();
    };
    stroke(last);
    const move = (e) => stroke(this.cell(e));
    addEventListener("pointermove", move);
    addEventListener("pointerup", () => { removeEventListener("pointermove", move); this.changed(); }, { once: true });
  }

  dot(x, y, colour) {
    if (x < 0 || y < 0 || x >= this.width || y >= this.height) return;
    this.pixels[y * this.width + x] = colour;
    if (this.mirror) this.pixels[y * this.width + this.width - 1 - x] = colour;
  }

  flood(x, y) {
    const { width, height, pixels } = this;
    const old = pixels[y * width + x];
    if (old === this.colour) return;
    const next = [[x, y]];
    while (next.length) {
      const [a, b] = next.pop();
      if (a < 0 || b < 0 || a >= width || b >= height || pixels[b * width + a] !== old) continue;
      pixels[b * width + a] = this.colour;
      next.push([a + 1, b], [a - 1, b], [a, b + 1], [a, b - 1]);
    }
  }

  /** Keeps the drawing in the middle, standing on the same ground. */
  resize(size) {
    if (!size) return;
    this.note();
    const { width, height, frames } = this;
    const left = Math.floor((size - width) / 2);
    this.width = this.height = size;
    this.frames = frames.map((frame) => {
      const next = this.empty();
      frame.forEach((c, i) => {
        const x = (i % width) + left;
        const y = Math.floor(i / width) + size - height;
        if (c && x >= 0 && y >= 0 && x < size && y < size) next[y * size + x] = c;
      });
      return next;
    });
    this.changed();
  }

  fresh() {
    this.note();
    this.frames = [this.empty()];
    this.at = 0;
    this.title = "";
    this.drawBar();
    this.changed();
  }

  key(event) {
    if (this.kind !== "sprite" || event.target.matches("input[type=text], select")) return;
    if (event.ctrlKey || event.metaKey) {
      if (event.key.toLowerCase() === "z") { event.preventDefault(); this.undo(event.shiftKey); }
      return;
    }
    const does = { b: () => { this.brush = "pencil"; }, e: () => { this.brush = "eraser"; }, f: () => { this.brush = "fill"; }, i: () => { this.brush = "pick"; }, m: () => { this.mirror = !this.mirror; },
      ",": () => { this.at = (this.at - 1 + this.frames.length) % this.frames.length; }, ".": () => { this.at = (this.at + 1) % this.frames.length; } }[event.key];
    if (!does) return;
    does();
    this.changed();
  }

  // --- on the screen ---

  draw() {
    const { clientWidth: w, clientHeight: hgt } = this.easel;
    if (!w || !hgt) return;
    this.canvas.hidden = this.kind !== "sprite";
    this.easel.classList.toggle("playing", this.kind === "vfx");
    if (this.kind !== "sprite") return;
    const by = Math.min(devicePixelRatio, 2);
    const zoom = Math.max(2, Math.floor(Math.min((w - 48) / this.width, (hgt - 48) / this.height)));
    const [wide, high] = [this.width * zoom, this.height * zoom];
    Object.assign(this.canvas, { width: wide * by, height: high * by });
    this.canvas.style.width = `${wide}px`;
    this.canvas.style.height = `${high}px`;
    const ctx = this.canvas.getContext("2d");
    ctx.scale(by, by);
    for (let y = 0; y < this.height; y++) for (let x = 0; x < this.width; x++) {
      ctx.fillStyle = (x + y) % 2 ? "#17171b" : "#101013";
      ctx.fillRect(x * zoom, y * zoom, zoom, zoom);
    }
    if (this.ghost && this.at > 0) {
      ctx.globalAlpha = 0.22;
      paint(ctx, this.frames[this.at - 1], this.width, zoom);
      ctx.globalAlpha = 1;
    }
    paint(ctx, this.pixels, this.width, zoom);
    if (zoom >= 8) {
      ctx.fillStyle = "rgb(255 255 255 / .05)";
      for (let x = 1; x < this.width; x++) ctx.fillRect(x * zoom, 0, 1, high);
      for (let y = 1; y < this.height; y++) ctx.fillRect(0, y * zoom, wide, 1);
    }
    if (this.mirror) {
      ctx.fillStyle = "rgb(192 159 210 / .7)";
      ctx.fillRect(wide / 2 - 0.5, 0, 1, high);
    }
  }

  /** The small playing copy of the sprite, or the large effect. */
  tick(now = performance.now()) {
    if (!this.shown) return;
    requestAnimationFrame((n) => this.tick(n));
    const sprite = this.kind === "sprite";
    const count = sprite ? this.frames.length : this.facts?.frames ?? 0;
    this.player.hidden = sprite ? count < 2 : !count;
    if (this.player.hidden) return;
    const fps = sprite ? this.fps : this.facts.fps;
    const pause = sprite || this.facts.loop ? 0 : 8; // an explosion rests before it comes again
    const at = Math.floor((now / 1000) * fps) % (count + pause);
    const wide = sprite ? this.width : this.facts.frame_width;
    const high = sprite ? this.height : this.facts.frame_height;
    if (this.player.width !== wide || this.player.height !== high) Object.assign(this.player, { width: wide, height: high });
    const ctx = this.player.getContext("2d");
    ctx.clearRect(0, 0, wide, high);
    if (sprite) paint(ctx, this.frames[at], wide);
    else if (at < count && this.sheet) ctx.drawImage(this.sheet, (at % this.facts.columns) * wide, Math.floor(at / this.facts.columns) * high, wide, high, 0, 0, wide, high);
  }

  // --- effects, files ---

  make() {
    const turn = this.turnNumber = (this.turnNumber ?? 0) + 1;
    return this.app.attempt(async () => {
      const made = await tryOut(this, { kind: "vfx", arguments: Object.fromEntries(Object.entries(this.effect).filter(([, v]) => v !== undefined)) });
      if (!made) return;
      const sheet = await createImageBitmap(new Blob([made.data], { type: "image/png" }));
      if (turn !== this.turnNumber) return;
      const first = !this.facts;
      [this.sheet, this.facts] = [sheet, made.facts];
      if (first) this.drawSide();
    });
  }

  open(file) {
    const { info } = file;
    if (file.kind === "vfx") {
      this.effect = { effect: info.effect, seed: info.seed, frames: info.frames, frame_px: info.frame_width, color: info.colors?.[0], second_color: info.colors?.[1] };
      this.title = file.name;
      this.turn("vfx");
      return;
    }
    if (!info.drawing) return void window.open(addressOf(file));
    this.note();
    const { palette, frames, mirror } = info.drawing;
    const rows = frames.map((f) => (mirror ? f.map((row) => row + [...row].reverse().join("")) : f));
    this.width = rows[0][0].length;
    this.height = rows[0].length;
    this.frames = rows.map((f) => f.flatMap((row) => [...row].map((c) => palette[c] ?? null)));
    this.at = 0;
    this.fps = info.fps ?? 8;
    this.title = file.name;
    this.turn("sprite");
    this.changed();
  }

  async save() {
    const name = this.name.value.trim();
    let made;
    if (this.kind === "vfx") made = await this.app.attempt(() => tool("forge_create_vfx", { ...Object.fromEntries(Object.entries(this.effect).filter(([, v]) => v !== undefined)), name: name || undefined }));
    else {
      const colours = [...new Set(this.frames.flat().filter(Boolean))];
      if (!colours.length) return toast(t("Draw something first."), { bad: true });
      if (colours.length > LETTERS.length) return toast(t("A sprite can have {n} colours at most.", { n: LETTERS.length }), { bad: true });
      const letter = new Map(colours.map((c, i) => [c, LETTERS[i]]));
      const frames = this.frames.map((f) => Array.from({ length: this.height }, (_, y) => f.slice(y * this.width, (y + 1) * this.width).map((c) => letter.get(c) ?? ".").join("")));
      made = await this.app.attempt(() => tool("forge_create_sprite", { name: name || "sprite", palette: Object.fromEntries([...letter].map(([c, l]) => [l, c])), frames, scale: this.scale, fps: this.fps }));
    }
    if (made) toast(t("Saved as “{name}”", { name: made.data.file.name }));
    return undefined;
  }
}

function paint(ctx, pixels, width, zoom = 1) {
  pixels.forEach((colour, i) => {
    if (!colour) return;
    ctx.fillStyle = colour;
    ctx.fillRect((i % width) * zoom, Math.floor(i / width) * zoom, zoom, zoom);
  });
}
