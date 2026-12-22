// Code: the files of a folder, tabs, two editors side by side, and a line about the state below.

import { call, get, post } from "../api.js";
import { CodeBox, languageOf } from "../codebox.js";
import { askText, confirm, fill, h, icon, toast, toggleMenu } from "../dom.js";
import { Tree, askForFolder, chooseFolder } from "../folder.js";
import { t } from "../i18n.js";

const at = (name, what = "file") => `/api/folders/code/${what}?path=${encodeURIComponent(name)}`;
const nameOf = (path) => path.split("/").at(-1);

export class Area {
  constructor(app, root) {
    this.app = app;
    this.root = root;
    root.className = "code";
    this.files = new Map(); // path -> {state, saved, seen, dirty, elsewhere}
    this.panes = [];
    this.side = 0; // the pane that is worked in
    this.tree = new Tree({ open: (path) => this.open(path), menu: (entry) => this.menu(entry) });
    this.draw();
  }

  show() {
    this.pane?.box.focus();
  }

  take(event) {
    if (event.kind === "folders") {
      if (event.folders.code?.path !== this.path) this.draw();
    } else if (event.kind === "files" && this.path) this.again();
  }

  get pane() {
    return this.panes[this.side];
  }

  get file() {
    return this.files.get(this.pane?.now);
  }

  // --- layout ---

  draw() {
    const folder = this.app.state.folders.code;
    this.path = folder?.path;
    this.files.clear();
    this.panes = [];
    this.side = 0;
    if (!folder) {
      fill(this.root, askForFolder(this.app, "code", { title: t("Open the code of your game"), about: t("Write scripts here and let the agents read and change them. What an agent reads is sent to its provider."), picture: "code" }));
      return;
    }
    this.find = h("input", { type: "search", placeholder: t("Search in all files"), "aria-label": t("Search in all files"), oninput: () => { clearTimeout(this.wait); this.wait = setTimeout(() => this.search(), 220); } });
    this.found = h("div", { class: "found", hidden: true });
    fill(this.root,
      h("div", { class: "explorer" },
        h("header", {}, h("b", { title: folder.path }, folder.name),
          h("button", { class: "quiet small-square", title: t("New file"), "aria-label": t("New file"), onclick: () => this.create() }, icon("plus")),
          h("button", { class: "quiet small-square", title: t("Another folder"), "aria-label": t("Another folder"), onclick: () => chooseFolder(this.app, "code") }, icon("folder"))),
        this.find, this.found, this.tree.el),
      h("div", { class: "editors" }, this.panesEl = h("div", { class: "panes" }), this.status = h("footer", { class: "status" })));
    this.addPane();
    this.list();
  }

  addPane() {
    const pane = { now: null, open: [] };
    pane.box = new CodeBox({ save: () => this.save(), change: () => this.changed(pane), move: (line, column) => { pane.at = [line, column]; this.drawStatus(); } });
    pane.tabs = h("div", { class: "file-tabs", role: "tablist" });
    pane.none = h("div", { class: "nothing" }, h("p", { class: "dim" }, t("Open a file from the list on the left.")));
    pane.el = h("div", { class: "pane", onfocusin: () => this.turn(pane), onpointerdown: () => this.turn(pane) }, h("header", {}, pane.tabs, pane.actions = h("div", { class: "row" })), pane.box.el, pane.none);
    this.panes.push(pane);
    this.panesEl.append(pane.el);
    this.drawPane(pane);
    return pane;
  }

  turn(pane) {
    const side = this.panes.indexOf(pane);
    if (side < 0 || side === this.side) return;
    this.side = side;
    this.tree.mark(pane.now);
    this.drawStatus();
    this.panes.forEach((p) => p.el.classList.toggle("now", p === pane && this.panes.length > 1));
  }

  drawPane(pane) {
    pane.box.el.hidden = !pane.now;
    pane.none.hidden = Boolean(pane.now);
    fill(pane.tabs, ...pane.open.map((path) => {
      const file = this.files.get(path);
      return h("div", { class: `file-tab${path === pane.now ? " now" : ""}${file?.dirty ? " dirty" : ""}` },
        h("button", { role: "tab", "aria-selected": String(path === pane.now), title: path, onclick: () => this.open(path, pane), onauxclick: (e) => e.button === 1 && this.close(path, pane) }, nameOf(path)),
        h("button", { class: "quiet small-square", "aria-label": t("Close “{name}”", { name: nameOf(path) }), onclick: () => this.close(path, pane) }, icon("close")));
    }));
    const button = (words, picture, onclick) => h("button", { class: "quiet square", title: words, "aria-label": words, onclick }, icon(picture));
    fill(pane.actions, ...[
      pane.now && h("div", { class: "menu-holder" }, h("button", { class: "button", "aria-haspopup": "true", "aria-expanded": "false", onclick: (e) => this.actions(e.currentTarget, pane) }, icon("wand"), t("Ask"))),
      pane.now && button(t("Find in this file"), "search", () => pane.box.find()),
      pane.now && button(t("Save"), "save", () => { this.turn(pane); this.save(); }),
      this.panes.length < 2 ? button(t("Two editors side by side"), "split", () => { this.addPane(); this.turn(this.panes[1]); this.panes.forEach((p) => this.drawPane(p)); })
        : button(t("Close this side"), "side", () => this.closePane(pane)),
    ].filter(Boolean));
    this.drawStatus();
  }

  async closePane(pane) {
    for (const path of [...pane.open]) if (!(await this.close(path, pane))) return;
    this.panes = this.panes.filter((p) => p !== pane);
    pane.el.remove();
    this.side = 0;
    this.panes[0].el.classList.remove("now");
    this.drawPane(this.panes[0]);
  }

  drawStatus() {
    if (!this.status) return;
    const { pane, file } = this;
    const problems = pane?.now ? pane.box.problems : 0;
    fill(this.status, ...(file ? [
      h("span", { class: file.elsewhere ? "bad" : "" }, file.elsewhere ? t("Changed by somebody else") : file.dirty ? t("Not saved yet") : t("Saved")),
      file.elsewhere && h("button", { class: "link", onclick: () => this.reload(pane.now) }, t("Load their version")),
      h("div", { class: "push" }),
      problems > 0 && h("span", { class: "bad" }, t("{n} problems", { n: problems })),
      h("span", {}, t("Line {line}, column {column}", { line: pane.at?.[0] ?? 1, column: pane.at?.[1] ?? 1 })), h("span", {}, "UTF-8"), h("span", {}, languageOf(pane.now) || t("Plain text")),
    ] : [h("span", {}, this.path)]).filter(Boolean));
  }

  // --- the list of files ---

  async list() {
    const found = await this.app.attempt(() => get("/api/folders/code/tree"));
    if (found) this.tree.fill(found.entries);
  }

  async search() {
    const words = this.find.value.trim();
    this.found.hidden = words.length < 2;
    this.tree.el.hidden = words.length >= 2;
    if (words.length < 2) return;
    const { found } = await this.app.attempt(() => get(`/api/folders/code/search?q=${encodeURIComponent(words)}`)) ?? { found: [] };
    fill(this.found, ...(found.length ? found.map((f) => h("button", { onclick: () => this.open(f.path, this.pane, f.line) }, h("b", {}, nameOf(f.path), f.line ? h("span", { class: "size" }, `:${f.line}`) : null), h("span", {}, f.text || f.path)))
      : [h("p", { class: "dim pad" }, t("Nothing was found."))]));
  }

  menu({ path, folder }) {
    return [
      folder && h("button", { onclick: () => this.create(`${path}/`) }, icon("plus"), t("New file in here")),
      h("button", { onclick: () => this.rename(path) }, icon("pen"), t("Rename or move")),
      !folder && h("button", { onclick: () => this.app.composer.insert(`\`${path}\``) }, icon("chat"), t("Mention in the message")),
      h("button", { class: "bad", onclick: () => this.remove(path, folder) }, icon("trash"), t("Delete")),
    ];
  }

  async create(start = "") {
    const path = await askText(t("New file"), { label: t("Name, with its folder"), value: start, go: t("Create file"), close: t("Close") });
    if (!path) return;
    await this.app.attempt(async () => {
      await call("PUT", "/api/folders/code/file", { path, text: "", seen: null });
      await this.list();
      await this.open(path);
    });
  }

  async rename(path) {
    const to = await askText(t("Rename or move"), { label: t("Name, with its folder"), value: path, go: t("Rename"), close: t("Close") });
    if (!to || to === path) return;
    await this.app.attempt(async () => {
      if ([...this.files].some(([p, f]) => (p === path || p.startsWith(`${path}/`)) && f.dirty)) return void toast(t("Save the open file first."), { bad: true });
      await post("/api/folders/code/move", { path, to });
      const next = (p) => (p === path ? to : p?.startsWith(`${path}/`) ? to + p.slice(path.length) : p);
      this.files = new Map([...this.files].map(([p, f]) => [next(p), f]));
      for (const pane of this.panes) { pane.open = pane.open.map(next); pane.now = next(pane.now); this.drawPane(pane); }
      await this.list();
    });
  }

  async remove(path, folder) {
    if (!(await confirm(t("Delete “{name}”?", { name: nameOf(path) }), folder ? t("The folder and everything in it goes to a bin that you can empty yourself.") : t("It goes to a bin that you can empty yourself."), { go: t("Delete"), keep: t("Keep it"), close: t("Close") }))) return;
    await this.app.attempt(async () => {
      await post("/api/folders/code/bin", { path });
      for (const pane of this.panes) for (const p of [...pane.open]) if (p === path || p.startsWith(`${path}/`)) await this.close(p, pane, true);
      await this.list();
    });
  }

  // --- files ---

  async open(path, pane = this.pane, line = 0) {
    pane = this.panes.find((p) => p.open.includes(path)) ?? pane; // a file is only open once
    if (!this.files.has(path)) {
      const file = await this.app.attempt(() => get(at(path)));
      if (!file) return;
      this.files.set(path, { state: pane.box.state(file.text, path), saved: file.text, seen: file.changed, dirty: false });
    }
    this.keep(pane);
    if (!pane.open.includes(path)) pane.open.push(path);
    this.turn(pane);
    this.showing = true;
    pane.now = path;
    pane.box.show(this.files.get(path).state);
    this.showing = false;
    this.tree.mark(path);
    this.drawPane(pane);
    if (line) pane.box.goTo(line);
    else pane.box.focus();
  }

  /** The history and the cursor of a file stay while another one is shown. */
  keep(pane) {
    const file = this.files.get(pane.now);
    if (file) file.state = pane.box.view.state;
  }

  changed(pane) {
    const file = this.files.get(pane.now);
    if (!file || this.showing) return;
    const dirty = pane.box.text !== file.saved;
    if (dirty !== file.dirty) {
      file.dirty = dirty;
      this.drawPane(pane);
    }
  }

  async close(path, pane, sure = false) {
    const file = this.files.get(path);
    if (!sure && file?.dirty && !(await confirm(t("Close “{name}” without saving?", { name: nameOf(path) }), t("What you wrote since the last save is lost."), { go: t("Close it"), keep: t("Keep it open"), close: t("Close") }))) return false;
    const index = pane.open.indexOf(path);
    pane.open.splice(index, 1);
    this.files.delete(path);
    if (pane.now === path) {
      pane.now = null;
      const next = pane.open[Math.min(index, pane.open.length - 1)];
      if (next) await this.open(next, pane);
    }
    this.drawPane(pane);
    return true;
  }

  save() {
    const { pane, file } = this;
    if (!file) return undefined;
    const path = pane.now;
    const { text } = pane.box;
    return this.app.attempt(async () => {
      if (file.elsewhere && !(await confirm(t("Save over the other version?"), t("Somebody else changed this file since you opened it. Saving replaces their change with yours."), { go: t("Save mine"), keep: t("Not now"), close: t("Close") }))) return;
      const seen = file.elsewhere ? (await get(at(path))).changed : file.seen;
      const now = await call("PUT", "/api/folders/code/file", { path, text, seen });
      Object.assign(file, { saved: text, seen: now.changed, elsewhere: false, dirty: pane.now === path && pane.box.text !== text });
      this.drawPane(pane);
    });
  }

  async reload(path) {
    const pane = this.panes.find((p) => p.open.includes(path));
    const now = await this.app.attempt(() => get(at(path)));
    if (!now || !pane) return;
    const state = pane.box.state(now.text, path);
    this.files.set(path, { state, saved: now.text, seen: now.changed, dirty: false });
    if (pane.now === path) pane.box.show(state);
    this.drawPane(pane);
  }

  /** An agent changed files: files without own changes are read again. */
  async again() {
    this.list();
    for (const [path, file] of [...this.files]) {
      const now = await get(at(path)).catch(() => null);
      if (!now || now.changed === file.seen || now.text === file.saved) continue;
      if (file.dirty) file.elsewhere = true;
      else await this.reload(path);
    }
    this.panes.forEach((p) => this.drawPane(p));
  }

  // --- the agents ---

  actions(button, pane) {
    const { text, from, to } = pane.box.chosen;
    const where = text.trim() ? t("lines {from} to {to} of `{path}`", { from, to, path: pane.now }) : `\`${pane.now}\``;
    const ask = (words, before) => h("button", { onclick: () => { this.app.talk = true; this.app.lay(); this.app.composer.write(t(before, { where })); } }, words);
    toggleMenu(button, [
      ask(t("Explain this"), "Explain what {where} does, in simple words."), ask(t("Look for mistakes"), "Look for mistakes in {where} and fix them."),
      ask(t("Make it simpler"), "Make {where} simpler without changing what it does."), ask(t("Add comments"), "Add short comments to {where} where they help."), ask(t("Something else"), "About {where}: "),
    ], { right: true });
  }
}
