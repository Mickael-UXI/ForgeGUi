// The reasoning meter: a bar of small tiles that heats up, and a pixel brain that is moved along it.

import { nameOf } from "./agents.js";
import { get } from "./api.js";
import { fill, h } from "./dom.js";
import { language, short, t } from "./i18n.js";
import { still } from "./sprites.js";
import { ink } from "./themes.js";

export const LEVELS = ["low", "medium", "high", "max"];
export const levelName = (level) => ({ low: t("Low"), medium: t("Medium"), high: t("High"), max: t("Maximum") })[level];

// d edge, m folds, l light, . nothing. Seen from the side, the front is on the left.
const BRAIN = [
  "....ddd.ddd....",
  "..ddlmmdmmmdd..",
  ".dlmdmmmmdmmmd.",
  ".dmmmddmmmdmmd.",
  "dlmmmmmdmmmddmd",
  "dmddmmmmddmmmmd",
  "dmmmddmmmmmdmmd",
  ".dmmmmmddmmmmd.",
  "..dddmmmmmddd..",
  ".....ddmmd.dd..",
  "......dmd......",
];
const HEAT = [["#3b3338", "#77666c", "#a38f94"], ["#5e2f22", "#c4703c", "#f0b06a"], ["#7d3320", "#f0a24a", "#fff1c9"], ["#c4552f", "#ffe6a3", "#ffffff"]];
const [WIDE, HIGH, TILE] = [396, 74, 6];
const EDGE = 34; // from the end of the track to the first place of the brain
const placeOf = (n) => EDGE + (n * (WIDE - 2 * EDGE)) / (LEVELS.length - 1);
const noise = (x, y) => { const v = Math.sin(x * 127.1 + y * 311.7) * 43758.5453; return v - Math.floor(v); };

export function brain(ctx, x, y, size, heat) {
  const colours = { d: HEAT[heat][0], m: HEAT[heat][1], l: HEAT[heat][2] };
  BRAIN.forEach((row, j) => [...row].forEach((c, i) => {
    if (c === ".") return;
    ctx.fillStyle = colours[c];
    ctx.fillRect(x + i * size, y + j * size, size, size);
  }));
}

/** The brain alone, for the button. */
export function brainPicture(level) {
  const canvas = h("canvas", { class: "brain", width: 30, height: 22, "aria-hidden": "true" });
  brain(canvas.getContext("2d"), 0, 0, 2, LEVELS.indexOf(level));
  return canvas;
}

export class Meter {
  constructor(app, to) {
    this.app = app;
    this.to = to;
    this.at = LEVELS.indexOf(app.state.preferences.level);
    this.shown = this.at; // where the brain is drawn; it slides to `at`
    this.canvas = h("canvas", { width: WIDE * 2, height: HIGH * 2, "aria-hidden": "true" });
    this.range = h("input", { type: "range", min: 0, max: 3, step: 1, value: this.at, "aria-label": t("Reasoning"), "aria-valuetext": levelName(LEVELS[this.at]),
      oninput: () => this.move(Number(this.range.value)), onchange: () => app.prefer({ level: LEVELS[this.at] }) });
    this.title = h("b");
    this.places = h("div", { class: "meter-levels" });
    this.about = h("p", { class: "meter-about", "aria-live": "polite" }, t("Asking what the model can do…"));
    this.el = h("div", { class: "meter" }, h("div", { class: "meter-in" },
      h("header", {}, h("span", {}, t("Reasoning")), this.title),
      h("div", { class: "meter-ends", "aria-hidden": "true" }, h("span", {}, t("Faster")), h("span", {}, t("More thorough"))),
      h("div", { class: "meter-track" }, this.canvas, this.range), this.places, this.about));
    this.draw();
    this.load();
  }

  async load() {
    try {
      this.agents = (await get(`/api/thinking/${this.to}`)).agents;
    } catch (problem) {
      this.failed = problem;
      this.agents = [];
    }
    this.draw();
  }

  get able() {
    return !this.agents || this.agents.some((a) => Object.keys(a.levels).length);
  }

  move(at) {
    this.at = at;
    this.range.setAttribute("aria-valuetext", levelName(LEVELS[at]));
    this.draw();
  }

  /** What one answer of everyone who takes part uses at a level. */
  cost(level) {
    const each = (this.agents ?? []).map((a) => a.levels[level]).filter(Boolean);
    if (!each.length) return null;
    const priced = each.filter((c) => c.dollars !== null);
    return { tokens: each.reduce((sum, c) => sum + c.tokens, 0), dollars: priced.length ? priced.reduce((sum, c) => sum + c.dollars, 0) : null, measured: each.every((c) => c.measured) };
  }

  draw() {
    const { able, agents } = this;
    this.range.disabled = !able;
    this.el.classList.toggle("off", !able);
    this.title.textContent = able ? levelName(LEVELS[this.at]) : t("Not adjustable");
    fill(this.places, ...LEVELS.map((level, n) => {
      const cost = this.cost(level);
      const none = agents && able && !cost;
      return h("span", { class: `${n === this.at && able ? "now" : ""}${none ? " none" : ""}`, onclick: () => { if (able && !none) { this.range.value = n; this.move(n); this.app.prefer({ level }); } } },
        h("strong", {}, levelName(level)), level === "medium" && h("small", {}, t("Balanced")),
        cost && h("small", {}, t("about {n} tokens", { n: short(rough(cost.tokens)) })), cost?.dollars != null && h("small", {}, dollars(cost.dollars)));
    }));
    if (agents) fill(this.about, this.words());
    this.animate();
  }

  words() {
    if (this.failed) return `${t(this.failed.message)} ${this.failed.hint ? t(this.failed.hint) : ""}`;
    if (!this.able) return t("This model does not let anyone choose how much it reasons, so nothing is sent.");
    const say = [];
    const list = (all) => new Intl.ListFormat(language).format(all.map((a) => nameOf(a.agent)));
    const without = this.agents.filter((a) => !Object.keys(a.levels).length);
    const plan = this.agents.filter((a) => a.plan && Object.keys(a.levels).length);
    if (without.length) say.push(t("{names} cannot be told.", { names: list(without) }));
    say.push(this.cost(LEVELS[this.at])?.measured ? t("The average of your own answers at this level.") : t("An estimate for one answer, until you have three of your own at this level."));
    if (plan.length) say.push(t("{names}: no price for each answer, a higher level uses up the plan’s limit sooner.", { names: list(plan) }));
    return say.join(" ");
  }

  animate() {
    cancelAnimationFrame(this.frame);
    const step = (time) => {
      const quiet = still();
      this.shown = quiet ? this.at : this.shown + (this.at - this.shown) * 0.28;
      if (Math.abs(this.at - this.shown) < 0.004) this.shown = this.at;
      this.paint(quiet ? 0 : time);
      const alive = this.canvas.isConnected || !this.seen;
      this.seen ||= this.canvas.isConnected;
      if (alive && !quiet && (this.shown !== this.at || this.at === 3)) this.frame = requestAnimationFrame(step);
    };
    this.frame = requestAnimationFrame(step);
  }

  paint(time) {
    const ctx = this.canvas.getContext("2d");
    ctx.setTransform(2, 0, 0, 2, 0, 0);
    ctx.clearRect(0, 0, WIDE, HIGH);
    const x = placeOf(this.shown);
    const [top, high] = [14, 46];
    ctx.fillStyle = ink("lift");
    ctx.beginPath();
    ctx.roundRect(0, top, WIDE, high, 9);
    ctx.fill();
    ctx.save();
    ctx.clip();
    ctx.fillStyle = ink("accent");
    for (let i = 0; i * TILE < WIDE; i++) {
      for (let j = 0; j * TILE < high; j++) {
        const along = (i * TILE) / WIDE;
        const lit = i * TILE < x && this.able;
        const flicker = time && this.at === 3 ? 0.82 + 0.18 * Math.sin(time / 320 + noise(j, i) * 40) : 1;
        ctx.globalAlpha = noise(i, j) ** (lit ? 1.6 - along : 1.6) * (lit ? 0.16 + 0.84 * along ** 1.3 : 0.1) * flicker;
        ctx.fillRect(i * TILE + 1, top + j * TILE + 1, TILE - 1, TILE - 1);
      }
    }
    ctx.restore();
    ctx.globalAlpha = 1;
    LEVELS.forEach((level, n) => {
      const usual = level === "medium"; // the usual one has a taller mark
      ctx.fillStyle = ink(usual ? "accent" : "edge-hi");
      ctx.fillRect(placeOf(n) - 2, usual ? top + 8 : top + high / 2 - 2, 4, usual ? high - 16 : 4);
    });
    const heat = this.able ? Math.round(this.shown) : 0;
    ctx.save();
    if (this.able && heat > 1) { ctx.shadowColor = HEAT[heat][1]; ctx.shadowBlur = heat * 14; }
    ctx.globalAlpha = this.able ? 1 : 0.5;
    brain(ctx, Math.round(x - 30), 15, 4, heat);
    ctx.restore();
  }
}

/** An estimate has no more than two figures that mean something. */
const rough = (n) => Number(n.toPrecision(2));

export const dollars = (value) => new Intl.NumberFormat(language, { style: "currency", currency: "USD", minimumFractionDigits: 2, maximumFractionDigits: value < 0.1 ? 3 : 2 }).format(value);
