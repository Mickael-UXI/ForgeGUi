// The screens of a game: ready ones to start from, every part changed by clicking on it, and what people would stumble over.

import { banner } from "../banners.js";
import { get, tool } from "../api.js";
import { fill, h, icon, slider, toast } from "../dom.js";
import { language, number, plain, t } from "../i18n.js";
import { Library, addressOf } from "../library.js";
import { tryOut } from "./sound.js";

const ROLES = [["primary", "Main button"], ["secondary", "Other buttons"], ["accent", "Selected"], ["panel", "Windows"], ["ink", "Text"], ["outline", "Outline"], ["good", "Good"], ["danger", "Danger"], ["page", "Behind it"]];
const WORDED = ["text", "title", "button", "window", "slot", "bar", "badge", "field"];

export class Area {
  constructor(app, root) {
    this.app = app;
    this.kind = "screen";
    this.look = { style: "cartoon", colors: {} };
    this.screen = { template: "shop", device: "phone_landscape", changed: {}, remove: [] };
    this.chosen = null;
    root.className = "maker interface";
    this.library = new Library(app, ["ui"], { use: (file) => this.open(file), line: (file) => (file.info.template !== undefined ? plain(file.info.device) : t("Kit")) });
    root.append(
      h("div", { class: "maker-side" }, banner("interface", t("Game screens")),
        h("div", { class: "switcher", role: "tablist" }, [["screen", t("Screens")], ["kit", t("Kit")]].map(([kind, words]) => h("button", { role: "tab", "data-kind": kind, onclick: () => this.turn(kind) }, words))),
        this.side = h("div", { class: "side-parts" }), this.library.el),
      h("div", { class: "maker-main" },
        h("div", { class: "easel" }, this.sheet = h("div", { class: "screen-sheet" }, this.picture = h("img", { alt: t("Preview of the screen"), draggable: "false" }), this.mark = h("div", { class: "part-mark", hidden: true }))),
        this.bar = h("div", { class: "maker-bar" }), this.knobs = h("div", { class: "knobs" })));
    this.picture.addEventListener("click", (event) => this.pick(event));
    this.library.load();
    app.attempt(async () => {
      this.choices = await get("/api/media/choices");
      this.turn("screen");
    });
  }

  take(event) {
    if (event.kind === "media") this.library.load();
    else if (event.kind === "stage" && event.project?.slug !== this.slug) {
      this.slug = event.project?.slug;
      this.library.load();
    }
  }

  save() {
    this.keep();
  }

  turn(kind) {
    if (!this.choices) return;
    this.kind = kind;
    this.chosen = null;
    for (const button of this.side.parentElement.querySelectorAll("[data-kind]")) button.setAttribute("aria-selected", String(button.dataset.kind === kind));
    this.drawSide();
    this.drawBar();
    this.make();
  }

  // --- the panels ---

  drawSide() {
    const { choices, screen, look } = this;
    const pads = (names, now, use) => h("div", { class: "pads wide" }, names.map((name) => h("button", { class: "pad", "aria-pressed": String(name === now), onclick: () => use(name) }, plain(name))));
    const colours = { ...choices.looks[look.style], ...look.colors };
    fill(this.side,
      this.kind === "screen" && h("section", {}, h("h3", {}, t("Start from")), pads(choices.templates, screen.template, (template) => {
        this.screen = { template, device: screen.device, changed: {}, remove: [] };
        this.chosen = null;
        this.redraw();
      })),
      this.kind === "screen" && h("section", {}, h("label", { class: "field" }, h("span", {}, t("Made for")), h("select", { onchange: (e) => { screen.device = e.target.value; this.chosen = null; this.redraw(); } },
        Object.entries(choices.devices).map(([name, [w, hgt]]) => h("option", { value: name, selected: name === screen.device }, `${plain(name)}, ${w} × ${hgt}`))))),
      h("section", {}, h("h3", {}, t("Style")), pads(Object.keys(choices.looks), look.style, (style) => {
        this.look = { style, colors: {} };
        this.redraw();
      })),
      h("section", {}, h("h3", {}, t("Colours")), h("div", { class: "roles" }, ROLES.map(([role, words]) => h("label", {}, h("input", { type: "color", value: colours[role].toLowerCase(), onchange: (e) => { look.colors[role] = e.target.value; this.redraw(); } }), h("span", {}, t(words))))),
        Object.keys(look.colors).length > 0 && h("button", { class: "button", onclick: () => { look.colors = {}; this.redraw(); } }, t("Colours of the style"))));
  }

  redraw() {
    this.drawSide();
    this.drawBar();
    return this.make();
  }

  drawBar() {
    const said = this.name?.value;
    this.name = h("input", { type: "text", maxlength: "60", value: said ?? "", placeholder: plain(this.kind === "kit" ? this.look.style : this.screen.template ?? this.screen.name ?? "screen"), "aria-label": t("Name of the file"), onkeydown: (e) => e.key === "Enter" && this.keep() });
    fill(this.bar, this.waiting = h("span", { class: "spin", hidden: true }),
      h("p", { class: "dim" }, this.kind === "kit" ? t("Saving writes every button, window and icon as a picture of its own.") : t("Click on a part to change it.")),
      h("div", { class: "push" }), this.name, h("button", { class: "button main", onclick: () => this.keep() }, t("Save to the project")));
  }

  drawKnobs() {
    if (this.kind === "kit") {
      const weak = Object.entries(this.facts.contrast);
      return fill(this.knobs, h("section", {}, h("h3", {}, t("How well text can be read")), h("p", { class: "dim" }, t("4.5 is the least for normal text.")),
        h("dl", { class: "facts" }, weak.flatMap(([what, value]) => [h("dt", {}, plain(what)), h("dd", { class: value < 4.5 ? "bad" : "" }, number(value, 1))]))));
    }
    const { findings } = this.facts;
    const part = this.facts.parts.find((p) => p.id === this.chosen);
    const name = (id) => {
      const said = this.facts.places.find((p) => p.id === id)?.text;
      return said ? (said.length > 24 ? `${said.slice(0, 23)}…` : said) : plain(id);
    };
    return fill(this.knobs,
      part ? this.drawPart(part) : h("section", {}, h("h3", {}, t("The parts")), h("div", { class: "chips" }, this.facts.parts.map((p) => h("button", { class: "chip", onclick: () => this.choose(p.id) }, name(p.id))))),
      h("section", {}, h("h3", {}, findings.length ? t("What people would stumble over") : t("Nothing to stumble over")),
        findings.length
          ? h("ul", { class: "findings" }, findings.map((f) => h("li", {}, h("button", { class: f.level, onclick: () => this.choose(f.part) }, h("b", {}, name(f.part)), h("span", {}, t(f.says))))))
          : h("p", { class: "dim" }, t("Sizes for fingers, gaps, contrast, cut text and the edges of the screen were measured."))));
  }

  drawPart(part) {
    const change = (about, wait = 0) => {
      const next = { ...(this.screen.changed[part.id] ?? part), ...about };
      for (const [key, value] of Object.entries(next)) if (value === undefined) delete next[key];
      this.screen.changed[part.id] = next;
      clearTimeout(this.wait);
      this.wait = setTimeout(() => this.make(), wait);
    };
    const place = this.facts.places.find((p) => p.id === part.id);
    const pick = (words, now, all, use) => h("label", { class: "field" }, h("span", {}, words), h("select", { onchange: (e) => use(e.target.value || undefined) }, all.map(([value, said]) => h("option", { value, selected: value === (now ?? "") }, said))));
    return h("section", {}, h("h3", {}, plain(part.id)),
      WORDED.includes(part.kind) && h("label", { class: "field" }, h("span", {}, t("Words")), h("input", { type: "text", maxlength: "400", value: part.text ?? "", oninput: (e) => change({ text: e.target.value }, 350) })),
      ["button", "slot", "icon", "picture"].includes(part.kind) && pick(t("Icon"), part.icon, [["", t("None")], ...this.choices.icons.map((n) => [n, plain(n)])], (v) => change({ icon: v })),
      ["button", "window", "badge", "bar", "text", "title", "icon", "card"].includes(part.kind) && pick(t("Colour"), ROLES.some(([r]) => r === part.color) ? part.color : "", [["", t("Of the style")], ...ROLES.map(([role, words]) => [role, t(words)])], (v) => change({ color: v })),
      part.kind === "button" && pick(t("State"), part.state, [["", plain("normal")], ...["pressed", "disabled"].map((v) => [v, plain(v)])], (v) => change({ state: v })),
      place && slider(t("Height"), { min: 12, max: Math.max(200, place.rect[3]), step: 1, value: place.rect[3], show: String, oninput: (v) => change({ height: v }, 200) }),
      h("div", { class: "row" },
        h("button", { class: "button", onclick: () => this.choose(null) }, t("Done")),
        h("button", { class: "button", onclick: () => this.take_out(part.id) }, icon("trash"), t("Take out"))));
  }

  // --- parts ---

  choose(id) {
    this.chosen = id;
    this.drawKnobs();
    this.drawMark();
  }

  drawMark() {
    const place = this.kind === "screen" && this.facts?.places?.find((p) => p.id === this.chosen);
    this.mark.hidden = !place;
    if (!place) return;
    const [w, hgt] = this.choices.devices[this.screen.device];
    const [x, y, wide, high] = place.rect;
    Object.assign(this.mark.style, { left: `${(x / w) * 100}%`, top: `${(y / hgt) * 100}%`, width: `${(wide / w) * 100}%`, height: `${(high / hgt) * 100}%` });
  }

  /** The smallest part under the pointer. A second click on it goes to the one around it. */
  pick(event) {
    if (this.kind !== "screen" || !this.facts) return;
    const box = this.picture.getBoundingClientRect();
    const [w, hgt] = this.choices.devices[this.screen.device];
    const x = ((event.clientX - box.left) / box.width) * w;
    const y = ((event.clientY - box.top) / box.height) * hgt;
    const known = new Set(this.facts.parts.map((p) => p.id));
    const under = this.facts.places.filter(({ id, rect: [a, b, c, d] }) => known.has(id) && x >= a && x <= a + c && y >= b && y <= b + d).sort((a, b) => a.rect[2] * a.rect[3] - b.rect[2] * b.rect[3]);
    const at = under.findIndex((p) => p.id === this.chosen);
    this.choose(under[(at + 1) % Math.max(1, under.length)]?.id ?? null);
  }

  take_out(id) {
    const { screen } = this;
    delete screen.changed[id];
    if (screen.template) screen.remove.push(id);
    else {
      const gone = new Set([id]);
      for (const part of screen.parts) if (gone.has(part.inside)) gone.add(part.id);
      screen.parts = screen.parts.filter((p) => !gone.has(p.id));
    }
    this.chosen = null;
    return this.make();
  }

  // --- making ---

  get wanted() {
    const { screen, look } = this;
    if (this.kind === "kit") return { kind: "ui_kit", arguments: { name: "x", ...look } };
    const changed = Object.values(screen.changed);
    const parts = screen.template ? changed : screen.parts.map((p) => screen.changed[p.id] ?? p);
    return { kind: "ui_screen", arguments: { name: "x", ...look, device: screen.device, language: screen.language ?? (language === "pt" ? "pt" : "en"), parts, ...(screen.template ? { template: screen.template, remove: screen.remove } : {}), ...(screen.backdrop ? { backdrop: screen.backdrop } : {}) } };
  }

  make() {
    const turn = this.turnNumber = (this.turnNumber ?? 0) + 1;
    const slow = setTimeout(() => { this.waiting.hidden = false; }, 250);
    return this.app.attempt(async () => {
      const { data, facts } = await tryOut(this.wanted).finally(() => {
        clearTimeout(slow);
        if (turn === this.turnNumber) this.waiting.hidden = true;
      });
      if (turn !== this.turnNumber) return;
      this.facts = facts;
      this.show_picture(URL.createObjectURL(new Blob([data], { type: "image/png" })));
      const typing = this.knobs.contains(document.activeElement) && document.activeElement.matches("input");
      if (!typing) this.drawKnobs();
      this.drawMark();
    });
  }

  show_picture(address) {
    if (this.address) URL.revokeObjectURL(this.address);
    this.address = address.startsWith("blob:") ? address : null;
    this.picture.src = address;
  }

  open(file) {
    return this.app.attempt(async () => {
      if (file.info.template === undefined) {
        this.look = { style: file.info.style, colors: file.info.colors ?? {} };
        return this.turn("kit");
      }
      const { parts, style, colors, device, language: said, backdrop, name } = await get(`/api/media/screen/${encodeURIComponent(file.name)}`);
      this.look = { style, colors };
      this.screen = { template: null, name, parts, device, language: said, backdrop, changed: {}, remove: [] };
      this.turn("screen");
      this.name.value = file.name;
      return this.show_picture(addressOf(file));
    });
  }

  async keep() {
    const { kind, arguments: args } = this.wanted;
    const name = this.name.value.trim() || this.name.placeholder;
    const made = await this.app.attempt(() => tool(kind === "ui_kit" ? "forge_create_ui_kit" : "forge_create_ui_screen", { ...args, name }));
    if (made) toast(t("Saved as “{name}”", { name: made.data.file.name }), { action: h("button", { class: "button", onclick: () => this.app.reveal(made.data.file.path) }, t("Show file")) });
  }
}
