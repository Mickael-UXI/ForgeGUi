// When a result is not what was wanted: say what is wrong, get another version, compare, go back.

import { nameOf } from "./agents.js";
import { get, post } from "./api.js";
import { dialog, fill, h, icon } from "./dom.js";
import { t } from "./i18n.js";
import { markdown } from "./markdown.js";

const REASONS = {
  error: "It has an error", not_asked: "It is not what I asked for", looks: "It does not look good",
  incomplete: "Something is missing", other: "Something else",
};
export const reasonInWords = (reason) => t(REASONS[reason] ?? REASONS.other);

/** The first request behind a correction of a correction. */
export function rootOf(messages, id) {
  const before = new Map(messages.filter((m) => m.author === "you").map((m) => [m.id, m.fix_of]));
  const seen = new Set([id]);
  while (before.get(id) && !seen.has(before.get(id))) seen.add(id = before.get(id));
  return id;
}

/** Of several versions the chosen one and what led to it. The server tells the agents the same. */
export function visible(messages, chosen) {
  const before = new Map(messages.filter((m) => m.author === "you").map((m) => [m.id, m.fix_of]));
  const shown = new Set();
  for (const [id, parent] of before) if (!parent) for (let at = chosen[id] ?? id; at && !shown.has(at); at = before.get(at)) shown.add(at);
  let head = null;
  return messages.filter((m) => {
    if (m.author === "you") head = m.id;
    return !head || shown.has(head);
  });
}

/** The end of the newest result: "Fix this", the versions, and the way between them. */
export class FixBar {
  constructor(app, chat) {
    this.app = app;
    this.chat = chat;
    this.open = false;
    this.el = h("section", { class: "fix", hidden: true, "aria-label": t("This result") });
  }

  /** The versions of the newest result, oldest first. */
  get versions() {
    const heads = this.chat.messages.filter((m) => m.author === "you");
    if (!heads.length) return [];
    const root = rootOf(heads, heads.at(-1).id);
    return heads.filter((m) => rootOf(heads, m.id) === root);
  }

  get now() {
    const [root] = this.versions;
    return root && (this.chat.chosen[root.id] ?? root.id);
  }

  draw() {
    const { messages, goal } = this.chat;
    const { run } = this.app.state;
    const busy = run?.conversation === this.chat.id;
    const settled = !goal.goal || ["met", "approved"].includes(goal.goal.status);
    this.el.hidden = busy || !settled || !messages.length || messages.at(-1).author === "you";
    if (this.el.hidden) {
      this.open = false;
      return void fill(this.el);
    }
    const { versions, now } = this;
    const at = versions.findIndex((v) => v.id === now);
    const go = (step, words, picture) => h("button", { class: "quiet square", title: words, "aria-label": words, disabled: Boolean(run) || !versions[at + step], onclick: () => this.use(versions[at + step].id) }, icon(picture));
    const many = versions.length > 1;
    fill(this.el, h("div", { class: "row" },
      h("button", { class: "button", "aria-expanded": String(this.open), disabled: Boolean(run), onclick: () => { this.open = !this.open; this.draw(); if (this.open) this.el.querySelector("input")?.focus(); this.el.scrollIntoView({ block: "nearest" }); } }, icon("pen"), t("Fix this")),
      many && h("div", { class: "version", role: "group", "aria-label": t("Versions") }, go(-1, t("The version before"), "back"), h("span", {}, t("Version {n} of {all}", { n: at + 1, all: versions.length })), go(1, t("The version after"), "right")),
      many && h("button", { class: "button", onclick: () => this.compare() }, icon("split"), t("Compare"))),
    this.open && this.form());
  }

  form() {
    const words = h("textarea", { class: "box", name: "text", rows: 3, maxlength: 20000, placeholder: t("For example: the roof is too flat and the door is missing"), "aria-label": t("What should be different?") });
    const { to } = this.app.composer;
    const who = { team: t("Team"), both: t("Both") }[to] ?? nameOf(to);
    return h("form", { onsubmit: (e) => this.send(e) },
      h("fieldset", { class: "reasons" }, h("legend", {}, t("What is wrong?")), Object.entries(REASONS).map(([id, about], i) => h("label", {},
        h("input", { type: "radio", name: "reason", value: id, checked: i === 0, onchange: () => { words.required = id === "other"; } }), h("span", {}, t(about))))),
      h("label", { class: "field" }, h("span", {}, t("What should be different?")), words),
      h("div", { class: "row" }, h("p", { class: "dim" }, t("This version is kept, with its scene and its files. {name} makes the new one.", { name: who })),
        h("button", { class: "button main" }, t("Make a new version"))));
  }

  async send(event) {
    event.preventDefault();
    const { reason, text } = event.target;
    const button = event.target.querySelector(".main");
    button.disabled = true;
    const made = await this.app.attempt(() => post(`/api/conversations/${this.chat.id}/fix`, { message: this.now, reason: reason.value, text: text.value, to: this.app.composer.to }));
    button.disabled = false;
    if (made) this.open = false;
    this.draw();
  }

  async use(id) {
    for (const button of this.el.querySelectorAll("button")) button.disabled = true;
    await this.app.attempt(() => post(`/api/conversations/${this.chat.id}/versions/${id}`));
    this.draw();
  }

  compare() {
    const { versions, now } = this;
    const at = versions.findIndex((v) => v.id === now);
    const other = versions[at].fix_of ?? versions[at + 1].id;
    const sides = [...versions].filter((v) => [now, other].includes(v.id)).map((v) => v.id); // the older one on the left
    new Comparison(this, sides).open();
  }
}

class Comparison {
  constructor(bar, sides) {
    this.bar = bar;
    this.sides = sides;
    this.path = `/api/conversations/${bar.chat.id}`;
    this.views = [];
    this.turn = 0;
  }

  open() {
    this.body = h("div", { class: "compare" });
    this.box = dialog(t("Compare the versions"), this.body, { size: "wide", close: t("Close"), onclose: () => this.clear() });
    this.draw();
  }

  clear() {
    this.turn++;
    for (const view of this.views) view.close();
    this.views = [];
  }

  async draw() {
    this.clear();
    const { turn } = this;
    const found = await this.bar.app.attempt(() => get(`${this.path}/compare/${this.sides[0]}/${this.sides[1]}`));
    if (!found || turn !== this.turn) return;
    const models = [found.left, found.right];
    const canvases = models.map((has) => has && h("canvas", { "aria-label": t("3D view") }));
    fill(this.body, h("div", { class: "pair" }, this.sides.map((id, i) => this.side(id, i, canvases[i], models.some(Boolean)))),
      found.files.length > 0 && h("section", {}, h("h3", {}, t("Files that differ")), found.files.map((f) => h("details", { open: found.files.length < 4 }, h("summary", {}, f.path),
        h("pre", { class: "diff" }, f.lines.map((line) => h("span", { class: { "+": "new", "-": "old", "@": "at" }[line[0]] ?? "" }, `${line}\n`))), f.more > 0 && h("p", { class: "dim" }, t("{n} more lines", { n: f.more }))))));
    if (!models.some(Boolean)) return;
    const { StageView } = await import("./stage.js"); // three.js is big
    if (turn !== this.turn) return;
    canvases.forEach((canvas, i) => {
      if (!canvas) return;
      const view = new StageView(canvas, { pick() {}, time() {}, moved() {}, posed() {}, move: () => this.follow(view) });
      this.views.push(view);
      view.show({ version: Date.now(), has_model: true, objects: [], rigs: [], clips: [], project: { slug: "compare" }, from: `${this.path}/versions/${this.sides[i]}/scene.glb` })
        .catch((error) => this.bar.app.attempt(() => { throw error; }));
    });
  }

  /** Both cameras stand at the same place, so the same detail is seen twice. */
  follow(view) {
    if (this.leading && this.leading !== view) return;
    this.leading = view;
    for (const other of this.views) if (other !== view) other.standLike(view);
    this.leading = null;
  }

  side(id, index, canvas, any) {
    const { versions, now, chat } = this.bar;
    const head = versions.find((v) => v.id === id);
    const from = chat.messages.indexOf(head);
    const to = chat.messages.findIndex((m, i) => i > from && m.author === "you");
    const said = chat.messages.slice(from + 1, to < 0 ? undefined : to).findLast((m) => m.role !== "reviewer" && m.role !== "tester" && m.parts.some((p) => p.kind === "text" && p.text.trim()));
    const choose = h("select", { "aria-label": index ? t("Version on the right") : t("Version on the left"), onchange: (e) => { this.sides[index] = e.target.value; this.draw(); } },
      versions.map((v, i) => h("option", { value: v.id, selected: v.id === id }, v.id === now ? t("Version {n}, in use", { n: i + 1 }) : t("Version {n}", { n: i + 1 }))));
    return h("article", { class: id === now ? "now" : "" }, h("header", {}, choose,
      id !== now && h("button", { class: "button", disabled: Boolean(this.bar.app.state.run), onclick: async () => { this.box.close(); await this.bar.use(id); } }, t("Go back to this version"))),
    head.reason && h("p", { class: "dim" }, `${reasonInWords(head.reason)}. ${head.parts.map((p) => p.text).join("\n")}`),
    any && h("div", { class: "scene" }, canvas || h("p", { class: "dim" }, t("There was no scene."))),
    h("div", { class: "body" }, said ? markdown(said.parts.filter((p) => p.kind === "text").map((p) => p.text).join("\n\n")) : h("p", { class: "dim" }, t("It has no text."))));
  }
}
