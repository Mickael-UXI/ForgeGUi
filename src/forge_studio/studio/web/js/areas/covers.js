// Thumbnails and icons: a template, the characters of the project, words to drag, and what is wrong at the size of a list.

import { banner } from "../banners.js";
import { get, post, tool } from "../api.js";
import { Camera, angle, drawPictures } from "../camera.js";
import { dialog, fill, h, icon, slider, toast } from "../dom.js";
import { number, plain, t } from "../i18n.js";
import { Library, addressOf } from "../library.js";
import { tryOut } from "./sound.js";

const percent = (v) => `${Math.round(v * 100)}%`;
const NO_WORDS = "icon";

export class Area {
  constructor(app, root) {
    this.app = app;
    this.cover = this.start("hero");
    this.chosen = null; // { kind, at }
    this.names = [];
    root.className = "maker interface covers";
    this.library = new Library(app, ["picture"], { use: (file) => this.open(file), line: (file) => (file.info.format ? plain(file.info.format) : t("Picture")) });
    root.append(
      h("div", { class: "maker-side" }, banner("covers", t("Covers and pictures")), this.side = h("div", { class: "side-parts" }), this.library.el),
      h("div", { class: "maker-main" },
        h("div", { class: "easel" }, this.sheet = h("div", { class: "screen-sheet" }, this.picture = h("img", { alt: t("Preview of the cover"), draggable: "false" }), this.mark = h("div", { class: "part-mark", hidden: true }))),
        this.bar = h("div", { class: "maker-bar" }), this.knobs = h("div", { class: "knobs" })));
    this.picture.addEventListener("pointerdown", (event) => this.grab(event));
    app.attempt(async () => {
      this.choices = await get("/api/media/choices");
      await this.refresh();
      this.redraw();
    });
  }

  start(template, kept = {}) {
    return { format: "roblox", title: { text: "" }, label: { text: "" }, subjects: [], background: {}, seed: 1, ...kept, template };
  }

  take(event) {
    if (event.kind === "media") this.refresh();
    else if (event.kind === "stage" && event.project?.slug !== this.slug) {
      this.slug = event.project?.slug;
      this.refresh();
    }
  }

  async refresh() {
    this.library.load();
    if (this.app.state.stage.project) this.names = (await get("/api/media/pictures")).names;
    else this.names = [];
    if (this.shelf) this.drawShelf();
  }

  save() {
    this.keep();
  }

  // --- the panels ---

  redraw() {
    this.drawSide();
    this.drawBar();
    return this.make();
  }

  drawSide() {
    const { choices, cover } = this;
    const words = (key, label, hint) => h("label", { class: "field" }, h("span", {}, label), h("input", { type: "text", maxlength: "60", value: cover[key].text, placeholder: hint, oninput: (e) => {
      cover[key].text = e.target.value;
      this.later(350);
    } }));
    fill(this.side,
      h("section", {}, h("h3", {}, t("Start from")), h("div", { class: "pads wide" }, choices.covers.map((name) => h("button", { class: "pad", "aria-pressed": String(name === cover.template), onclick: () => {
        const kept = { format: name === NO_WORDS ? "roblox_icon" : cover.template === NO_WORDS ? "roblox" : cover.format, title: { text: cover.title.text }, label: { text: cover.label.text }, subjects: cover.subjects.map(({ picture }) => ({ picture })) };
        if (name === "before_after" && kept.subjects.length === 1) kept.subjects.push({ ...kept.subjects[0] }); // the same one, small and large
        this.cover = this.start(name, kept);
        this.chosen = null;
        this.redraw();
      } }, plain(name))))),
      h("section", {}, h("label", { class: "field" }, h("span", {}, t("Made for")), h("select", { onchange: (e) => { cover.format = e.target.value; this.make(); } },
        Object.entries(choices.formats).map(([name, [w, hgt]]) => h("option", { value: name, selected: name === cover.format }, `${plain(name)}, ${w} × ${hgt}`))))),
      cover.template !== NO_WORDS && h("section", {}, h("h3", {}, t("Words")), words("title", t("Large, 1 to 4 words"), t("Boss fight")), words("label", t("Small label"), t("Update 2"))),
      h("section", {}, h("h3", {}, t("Who is on it")), this.shelf = h("div", {}),
        h("div", { class: "row" }, h("button", { class: "button", onclick: () => this.photograph() }, icon("picture"), t("Take a picture of the scene")), h("button", { class: "button", onclick: () => this.paint() }, icon("spark"), t("Draw with AI")))),
      h("section", { class: "side-back" }));
    this.drawShelf();
    this.drawBack();
  }

  drawShelf() {
    const { cover } = this;
    drawPictures(this.shelf, this.names, {
      chosen: (name) => cover.subjects.some((s) => s.picture === name),
      empty: t("Take a picture of a character first. It is cut out by itself."),
      use: (name) => {
        const at = cover.subjects.findIndex((s) => s.picture === name);
        if (at >= 0) cover.subjects.splice(at, 1);
        else if (cover.subjects.length < 8) cover.subjects.push({ picture: name });
        this.chosen = null;
        this.drawShelf();
        this.make();
      },
    });
  }

  drawBack() {
    const { choices, cover } = this;
    const back = { ...this.facts?.back, ...cover.background };
    const set = (about, wait = 0) => {
      Object.assign(cover.background, about);
      for (const [key, value] of Object.entries(cover.background)) if (value === undefined) delete cover.background[key];
      this.later(wait);
    };
    const colour = (key, words) => h("label", {}, h("input", { type: "color", value: (back[key] ?? "#000000").toLowerCase(), onchange: (e) => set({ [key]: e.target.value }) }), h("span", {}, words));
    const effects = new Set(cover.effects ?? this.facts?.effects ?? []);
    fill(this.side.querySelector(".side-back"), h("h3", {}, t("Behind it")),
      h("div", { class: "chips" }, choices.backs.map((kind) => h("button", { class: "chip", "aria-pressed": String(!back.picture && kind === back.kind), onclick: () => set({ kind, picture: undefined }) }, plain(kind)))),
      h("div", { class: "roles" }, colour("color", t("Middle")), colour("second_color", t("Edges"))),
      this.names.length > 0 && h("label", { class: "field" }, h("span", {}, t("Picture instead")), h("select", { onchange: (e) => set({ picture: e.target.value || undefined, ...(e.target.value ? { blur: 0.008, dark: 0.15 } : { blur: undefined, dark: undefined }) }) }, [["", t("None")], ...this.names.map((n) => [n, n])].map(([value, said]) => h("option", { value, selected: value === (back.picture ?? "") }, said)))),
      h("div", { class: "chips" }, choices.effects.map((name) => h("button", { class: "chip", "aria-pressed": String(effects.has(name)), onclick: () => {
        if (!effects.delete(name)) effects.add(name);
        cover.effects = [...effects];
        this.make();
      } }, plain(name)))),
      slider(t("Dark corners"), { min: 0, max: 1, step: 0.05, value: cover.vignette ?? this.facts?.vignette ?? 0, show: percent, oninput: (vignette) => { cover.vignette = vignette; this.later(200); } }));
  }

  drawBar() {
    const said = this.name?.value;
    this.name = h("input", { type: "text", maxlength: "60", value: said ?? "", placeholder: plain(this.cover.template), "aria-label": t("Name of the file"), onkeydown: (e) => e.key === "Enter" && this.keep() });
    fill(this.bar, this.waiting = h("span", { class: "spin", hidden: true }), h("p", { class: "dim" }, t("Drag the parts to where you want them.")),
      h("div", { class: "push" }),
      h("button", { class: "button", title: t("Other sparkles"), "aria-label": t("Other sparkles"), onclick: () => { this.cover.seed += 1; this.make(); } }, icon("dice")),
      this.name, h("button", { class: "button main", onclick: () => this.keep() }, t("Save to the project")));
  }

  drawKnobs() {
    const { findings } = this.facts;
    const part = this.chosen && this.partOf(this.chosen);
    fill(this.knobs,
      part ? this.drawPart(part) : h("section", {}, h("h3", {}, t("The parts")),
        h("div", { class: "chips" }, this.facts.placed.map((p) => h("button", { class: "chip", onclick: () => this.choose(p) }, p.kind === "mark" ? plain(p.name) : p.name))),
        h("h3", {}, t("Add")), h("div", { class: "chips" }, [...this.choices.marks, "star", "fire", "crown", "skull"].filter((k) => this.choices.marks.includes(k) || this.choices.icons.includes(k)).map((kind) => h("button", { class: "chip", onclick: () => this.addMark(kind) }, plain(kind))))),
      h("section", {}, h("h3", {}, t("In a list")), h("p", { class: "dim" }, t("This is how small most people see it first.")), h("img", { class: "in-a-list", src: this.picture.src, alt: t("The cover at the size of a list") })),
      h("section", {}, h("h3", {}, findings.length ? t("What people would stumble over") : t("Nothing to stumble over")),
        findings.length
          ? h("ul", { class: "findings" }, findings.map((f) => h("li", {}, h("button", { class: f.level, onclick: () => { const p = this.facts.placed.find((q) => q.name === f.part); if (p) this.choose(p); } }, h("b", {}, f.part), h("span", {}, t(f.says))))))
          : h("p", { class: "dim" }, t("Size and contrast of the words, covered faces and cut edges were measured."))));
  }

  drawPart({ kind, set, now }) {
    const change = (about, wait = 180) => {
      Object.assign(set, about);
      this.later(wait);
    };
    const on = (key, label, colour) => h("label", { class: "tick" }, h("input", { type: "checkbox", checked: now[key] !== "none", onchange: (e) => change({ [key]: e.target.checked ? colour : "none" }, 0) }), h("span", {}, label));
    const place = this.placeOf(this.chosen);
    const words = kind === "words";
    return h("section", {}, h("h3", {}, kind === "mark" ? plain(now.kind) : place?.name ?? ""),
      kind === "subject"
        ? slider(t("Size"), { min: 0.1, max: 2.5, step: 0.01, value: now.height, show: percent, oninput: (height) => change({ height }) })
        : slider(t("Size"), { min: 0.03, max: words ? 0.5 : 1, step: 0.005, value: now.size, show: percent, oninput: (size) => change({ size }) }),
      kind !== "mark" && slider(t("Lean"), { min: -45, max: 45, step: 1, value: now.tilt, show: angle, oninput: (tilt) => change({ tilt }) }),
      words && h("label", { class: "field" }, h("span", {}, t("Letters")), h("select", { onchange: (e) => change({ font: e.target.value }, 0) }, this.choices.fonts.map((f) => h("option", { selected: f === now.font }, f)))),
      kind !== "subject" && h("label", { class: "field" }, h("span", {}, t("Colour")), h("input", { type: "color", value: now.color.toLowerCase(), onchange: (e) => change({ color: e.target.value }, 0) })),
      words && on("outline", t("Outline"), "#000000"),
      kind === "subject" && on("outline", t("White line around it"), "#FFFFFF"),
      kind === "subject" && on("glow", t("Light behind it"), "#FFFFFF"),
      h("div", { class: "row" },
        kind === "subject" && h("button", { class: "button", onclick: () => change({ flip: !now.flip }, 0) }, icon("mirror"), t("Mirror")),
        h("button", { class: "button", onclick: () => this.choose(null) }, t("Done")),
        h("button", { class: "button", onclick: () => this.takeOut() }, icon("trash"), t("Take out"))));
  }

  // --- parts ---

  /** Which of the words are sent, in order. */
  get said() {
    const { cover } = this;
    if (cover.template === NO_WORDS) return [];
    if (cover.template === "versus") cover.vs ??= { text: "VS" };
    return ["vs", "title", "label"].filter((role) => (role !== "vs" || cover.template === "versus") && cover[role]?.text.trim());
  }

  partOf({ kind, at }) {
    const { cover, facts } = this;
    if (kind === "subject") return cover.subjects[at] && facts.subjects[at] && { kind, set: cover.subjects[at], now: { ...facts.subjects[at], ...cover.subjects[at] } };
    if (kind === "words") return this.said[at] && facts.words[at] && { kind, set: cover[this.said[at]], now: { ...facts.words[at], ...cover[this.said[at]] } };
    if (!facts.marks[at]) return null;
    cover.marks ??= facts.marks.map((m) => ({ ...m }));
    return { kind, set: cover.marks[at], now: { ...cover.marks[at] } };
  }

  placeOf(part) {
    return part && this.facts?.placed.find((p) => p.kind === part.kind && p.at === part.at);
  }

  choose(part) {
    this.chosen = part && { kind: part.kind, at: part.at };
    this.drawKnobs();
    this.drawMark();
  }

  addMark(kind) {
    this.cover.marks ??= this.facts.marks.map((m) => ({ ...m }));
    this.cover.marks.push(kind === "arrow" ? { kind, x: 0.3, y: 0.3, to_x: 0.5, to_y: 0.45, size: 0.14, color: "#ff2d2d" } : { kind, x: 0.75, y: 0.3, size: 0.25, color: "#ffd91f" });
    this.chosen = { kind: "mark", at: this.cover.marks.length - 1 };
    return this.make();
  }

  takeOut() {
    const { kind, at } = this.chosen;
    const { cover } = this;
    if (kind === "subject") cover.subjects.splice(at, 1);
    else if (kind === "words") cover[this.said[at]] = { text: "" };
    else this.partOf(this.chosen) && cover.marks.splice(at, 1);
    this.chosen = null;
    this.redraw();
  }

  drawMark(dx = 0, dy = 0) {
    const place = this.placeOf(this.chosen);
    this.mark.hidden = !place;
    if (!place) return;
    const [a, b, c, d] = place.box;
    Object.assign(this.mark.style, { left: `${(a + dx) * 100}%`, top: `${(b + dy) * 100}%`, width: `${(c - a) * 100}%`, height: `${(d - b) * 100}%` });
  }

  /** The smallest part under the pointer is taken along; without moving, the click only chooses it. */
  grab(event) {
    if (!this.facts || event.button) return;
    const frame = this.picture.getBoundingClientRect();
    const at = (e) => [(e.clientX - frame.left) / frame.width, (e.clientY - frame.top) / frame.height];
    const [x, y] = at(event);
    const area = ({ box: [a, b, c, d] }) => (c - a) * (d - b);
    const under = this.facts.placed.filter(({ box: [a, b, c, d] }) => x >= a && x <= c && y >= b && y <= d).sort((p, q) => area(p) - area(q));
    this.choose(under[0] ?? null);
    const part = this.chosen && this.partOf(this.chosen);
    if (!part) return;
    event.preventDefault();
    this.picture.setPointerCapture(event.pointerId);
    const from = { ...part.now };
    let moved = [0, 0];
    const move = (e) => {
      const now = at(e);
      moved = [now[0] - x, now[1] - y];
      this.drawMark(...moved);
    };
    const drop = () => {
      this.picture.removeEventListener("pointermove", move);
      this.picture.removeEventListener("pointerup", drop);
      this.picture.removeEventListener("pointercancel", drop);
      const [dx, dy] = moved;
      if (Math.hypot(dx, dy) < 0.004) return this.drawMark();
      const inside = (v) => Math.min(1.5, Math.max(-0.5, Math.round(v * 1000) / 1000));
      part.set.x = inside(from.x + dx);
      part.set.y = inside(from.y + dy);
      if (from.kind === "arrow") Object.assign(part.set, { to_x: inside(from.to_x + dx), to_y: inside(from.to_y + dy) });
      return this.make();
    };
    this.picture.addEventListener("pointermove", move);
    this.picture.addEventListener("pointerup", drop);
    this.picture.addEventListener("pointercancel", drop);
  }

  // --- making ---

  get wanted() {
    const { template, format, subjects, background, seed, marks, effects, vignette } = this.cover;
    const texts = this.said.map((role) => ({ ...this.cover[role], text: this.cover[role].text.trim(), role }));
    return { kind: "thumbnail", arguments: { name: "x", template, format, subjects, background, seed, texts, ...(marks && { marks }), ...(effects && { effects }), ...(vignette !== undefined && { vignette }) } };
  }

  later(wait) {
    clearTimeout(this.wait);
    this.wait = setTimeout(() => this.make(), wait);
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
      if (this.address) URL.revokeObjectURL(this.address);
      this.address = this.picture.src = URL.createObjectURL(new Blob([data], { type: "image/png" }));
      const busy = (el) => el.contains(document.activeElement) && document.activeElement.matches("input[type=range], input[type=color]");
      if (!busy(this.knobs)) this.drawKnobs();
      else this.knobs.querySelector(".in-a-list")?.setAttribute("src", this.address);
      if (!busy(this.side)) this.drawBack();
      this.drawMark();
    });
  }

  open(file) {
    const { info } = file;
    if (!info.template) return window.open(addressOf(file), "_blank", "noopener");
    const texts = [...(info.texts ?? [])];
    if (info.title) texts.push({ text: info.title, role: "title" });
    if (info.subtitle) texts.push({ text: info.subtitle, role: "label" });
    const role = (name) => texts.find((w) => w.role === name) ?? { text: "" };
    const { format, subjects = [], background = {}, seed = 1, marks, effects, vignette } = info;
    const clean = (o) => Object.fromEntries(Object.entries(o).filter(([, v]) => v !== null && v !== undefined));
    this.cover = clean({ ...this.start(info.template, { format, seed, title: clean(role("title")), label: clean(role("label")), subjects: subjects.map(clean), background: clean(background) }), marks: marks?.map(clean), effects, vignette });
    if (role("vs").text) this.cover.vs = clean(role("vs"));
    this.chosen = null;
    this.redraw();
    this.name.value = file.name;
    return undefined;
  }

  async keep() {
    const name = this.name.value.trim() || this.name.placeholder;
    const made = await this.app.attempt(() => tool("forge_create_thumbnail", { ...this.wanted.arguments, name }));
    if (made) toast(t("Saved as “{name}”", { name: made.data.file.name }), { action: h("button", { class: "button", onclick: () => this.app.reveal(made.data.file.path) }, t("Show file")) });
  }

  // --- new pictures ---

  add(name) {
    this.cover.subjects.push({ picture: name });
    this.chosen = null;
    this.drawShelf();
    return this.make();
  }

  photograph() {
    const camera = new Camera(this.app, { more: () => ({ transparent: true, ...(clip.value ? { clip: clip.value, clip_time: time } : {}) }) });
    let time = 0;
    const clips = this.app.state.stage.clips ?? [];
    const clip = h("select", { onchange: () => camera.change({}, 0) }, [["", t("As it stands")], ...clips.map((c) => [c.name, c.name])].map(([value, said]) => h("option", { value }, said)));
    const go = h("button", { class: "button main", disabled: !camera.hasScene, onclick: () => this.app.attempt(async () => {
      go.disabled = true;
      go.textContent = t("Taking the picture…");
      try {
        const made = await tool("forge_render_preview", { ...camera.set, ...camera.more(), name: "cover", width: 960, height: 960, samples: 24 });
        box.close();
        await this.refresh();
        await this.add(made.data.path.split(/[\\/]/).at(-1).replace(/\.png$/, ""));
      } finally {
        go.disabled = false;
        go.textContent = t("Take the picture");
      }
    }) }, t("Take the picture"));
    const box = dialog(t("Take a picture of the scene"), h("div", { class: "photo" }, camera.view, h("div", { class: "photo-knobs" }, camera.knobs(this.choices.lights.filter((l) => l !== "plain")),
      clips.length > 0 && h("section", {}, h("h3", {}, t("Pose")), h("label", { class: "field" }, h("span", {}, t("Animation")), clip), slider(t("Moment"), { min: 0, max: 3, step: 0.05, value: 0, show: (v) => `${number(v, 2)} s`, oninput: (v) => { time = v; camera.change({}); } })),
      h("div", { class: "row end" }, go))), { size: "wide", close: t("Close") });
    camera.see();
  }

  paint() {
    if (!this.app.state.accounts.chatgpt?.key?.source) {
      return toast(t("Drawing with AI needs an OpenAI API key."), { hint: t("Add one in Settings, Accounts. A ChatGPT plan does not cover it, and OpenAI bills each picture to the key."), action: h("button", { class: "button", onclick: () => this.app.openAccounts() }, t("Open accounts")) });
    }
    const choice = (label, name, all) => h("label", { class: "field" }, h("span", {}, label), h("select", { name }, all.map(([value, said]) => h("option", { value }, said))));
    const from = new Set();
    const shelf = h("div", {});
    const drawShelf = () => drawPictures(shelf, this.names, { chosen: (n) => from.has(n), empty: t("The project has no pictures yet."), use: (n) => { if (!from.delete(n) && from.size < 4) from.add(n); drawShelf(); } });
    drawShelf();
    const go = h("button", { class: "button main" }, t("Draw it"));
    const form = h("form", { onsubmit: (e) => {
      e.preventDefault();
      this.app.attempt(async () => {
        const said = Object.fromEntries(new FormData(form));
        go.disabled = true;
        go.textContent = t("Drawing, up to two minutes…");
        try {
          const file = await post("/api/media/paint", { ...said, transparent: said.transparent === "on", name: said.prompt.split(/\s+/).slice(0, 4).join(" ").slice(0, 60), pictures: [...from] });
          box.close();
          toast(t("Drew “{name}”", { name: file.name }), { hint: file.info.about_dollars !== undefined ? t("It cost about ${cost}.", { cost: number(file.info.about_dollars, 3) }) : "" });
          await this.refresh();
          if (said.transparent === "on") await this.add(file.name);
          else {
            Object.assign(this.cover.background, { picture: file.name });
            await this.make();
          }
        } finally {
          go.disabled = false;
          go.textContent = t("Draw it");
        }
      });
    } },
    h("label", { class: "field" }, h("span", {}, t("What should be on it?")), h("textarea", { name: "prompt", rows: "4", maxlength: "8000", required: true, placeholder: t("A fox knight in heavy armour looks up at a glowing gate, evening light from the left, painted, close to the camera") })),
    h("div", { class: "row fields" }, choice(t("Shape"), "shape", [["wide", t("Wide")], ["square", t("Square")], ["tall", t("Tall")]]), choice(t("Quality"), "quality", [["low", t("Low, for a try")], ["medium", t("Medium")], ["high", t("High, costs the most")]]), choice(t("Model"), "model", [["fast", t("Fast")], ["precise", t("Precise, for changes")]])),
    h("label", { class: "tick" }, h("input", { type: "checkbox", name: "transparent" }), h("span", {}, t("No background, to put it on a cover"))),
    h("p", { class: "field" }, h("span", {}, t("Start from pictures of the project (up to 4)"))), shelf,
    h("p", { class: "dim" }, t("OpenAI bills this to your API key. The pictures you choose here are sent to OpenAI.")),
    h("div", { class: "row end" }, go));
    form.elements.quality.value = "medium";
    const box = dialog(t("Draw with AI"), h("div", { class: "dialog-body" }, form), { close: t("Close") });
    return undefined;
  }
}
