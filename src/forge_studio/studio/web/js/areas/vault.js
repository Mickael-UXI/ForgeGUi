// The Obsidian vault: its notes as a map, one note beside it, and an editor.

import { call, get, post } from "../api.js";
import { CodeBox } from "../codebox.js";
import { askText, confirm, fill, h, icon, toast, toggleMenu } from "../dom.js";
import { Tree, askForFolder, chooseFolder } from "../folder.js";
import { number, t } from "../i18n.js";
import { NoteMap } from "../notemap.js";
import { markdown } from "../markdown.js";

const stem = (path) => path.split("/").at(-1).replace(/\.md$/, "");
const WIKI = /!?\[\[([^\]|#^\n]+)(?:[#^][^\]|\n]*)?(?:\|([^\]\n]+))?\]\]/g;

export class Area {
  constructor(app, root) {
    this.app = app;
    this.root = root;
    root.className = "vault";
    this.now = null; // path of the note beside the map
    this.draw();
  }

  show() {
    this.shown = true;
    this.map?.wake();
  }

  hide() {
    this.shown = false;
    this.map?.sleep();
  }

  take(event) {
    if (event.kind === "folders") {
      if (event.folders.vault?.path !== this.path) this.draw();
    } else if (event.kind === "files" && this.path) {
      this.load();
      if (this.now && !this.box) this.open(this.now);
    }
  }

  save() {
    if (this.box) this.keep();
  }

  // --- layout ---

  draw() {
    const { vault } = this.app.state.folders;
    this.map?.sleep();
    this.path = vault?.path;
    this.box = this.map = this.now = null;
    if (!vault) {
      fill(this.root, askForFolder(this.app, "vault", { title: t("Connect your Obsidian vault"), about: t("Read, write and search your notes here, and let the agents use them. What an agent reads is sent to its provider."), picture: "vault" }));
      return;
    }
    this.find = h("input", { type: "search", placeholder: t("Search notes, #tag"), "aria-label": t("Search notes"), oninput: () => { clearTimeout(this.wait); this.wait = setTimeout(() => this.search(), 200); } });
    this.found = h("div", { class: "found floating", hidden: true });
    this.tree = new Tree({ open: (path) => (path.endsWith(".md") ? this.open(path) : toast(t("Only notes can be opened here."))) });
    this.files = h("div", { class: "vault-files", hidden: true }, this.tree.el);
    this.map = new NoteMap({ pick: (path) => this.open(path), new: (folder) => this.create(folder) });
    fill(this.root,
      h("header", { class: "vault-top" },
        h("div", { class: "vault-find" }, icon("search"), this.find, this.found),
        h("div", { class: "push" }),
        h("button", { class: "button", onclick: () => this.today() }, icon("today"), t("Today’s note")),
        h("button", { class: "button", "aria-pressed": "false", onclick: (e) => { this.files.hidden = !this.files.hidden; e.currentTarget.setAttribute("aria-pressed", String(!this.files.hidden)); } }, icon("folder"), t("Files")),
        h("button", { class: "button main", onclick: () => this.create() }, icon("plus"), t("New note")),
        h("div", { class: "menu-holder" }, h("button", { class: "quiet square", "aria-label": t("More"), "aria-haspopup": "true", "aria-expanded": "false", onclick: (e) => toggleMenu(e.currentTarget, [
          h("button", { onclick: () => chooseFolder(this.app, "vault") }, icon("folder"), t("Another vault")),
          h("button", { onclick: () => this.app.openAccounts("safety") }, icon("skill"), t("What the agents may do here")),
          h("button", { onclick: () => this.app.attempt(() => call("PUT", "/api/folders/vault", { path: null })) }, icon("out"), t("Disconnect this vault")),
        ], { right: true }) }, icon("dots")))),
      h("div", { class: "vault-desk" }, this.files, this.middle = h("div", { class: "vault-middle" }, this.map.el, this.count = h("p", { class: "vault-count" })), this.panel = h("aside", { class: "note-panel", hidden: true })));
    this.load();
    if (this.shown) this.map.wake();
  }

  async load() {
    const [graph, tree] = await Promise.all(["/api/vault/graph", "/api/folders/vault/tree"].map((path) => this.app.attempt(() => get(path))));
    if (!graph || !this.map) return;
    this.notes = graph.notes;
    this.map.fill(graph);
    this.map.mark(this.now);
    if (tree) this.tree.fill(tree.entries);
    fill(this.count, h("b", {}, number(graph.all)), ` ${t("notes")}  `, h("b", {}, number(graph.links.length)), ` ${t("connections")}`, graph.all > graph.notes.length ? h("span", { class: "dim" }, ` ${t("The map shows the first {n}.", { n: number(graph.notes.length) })}`) : "");
  }

  async search() {
    const words = this.find.value.trim();
    this.found.hidden = words.length < 2;
    this.map.only(null);
    if (words.length < 2) return;
    let paths;
    if (words.startsWith("#")) {
      paths = this.notes.filter((n) => n.tags.some((tag) => `#${tag}`.toLowerCase().startsWith(words.toLowerCase()))).map((n) => ({ path: n.path, text: n.tags.map((tag) => `#${tag}`).join(" ") }));
    } else paths = (await this.app.attempt(() => get(`/api/folders/vault/search?q=${encodeURIComponent(words)}`)))?.found.filter((f) => f.path.endsWith(".md")) ?? [];
    if (this.find.value.trim() !== words) return;
    this.map.only(new Set(paths.map((f) => f.path)));
    fill(this.found, ...(paths.length ? paths.slice(0, 80).map((f) => h("button", { onclick: () => { this.found.hidden = true; this.map.only(null); this.open(f.path); } }, h("b", {}, stem(f.path)), h("span", {}, f.text || f.path))) : [h("p", { class: "dim pad" }, t("Nothing was found."))]));
  }

  // --- one note ---

  async open(path) {
    if (this.box && !(await this.leave())) return;
    const note = await this.app.attempt(() => get(`/api/vault/note?path=${encodeURIComponent(path)}`));
    if (!note) return;
    this.now = path;
    this.note = note;
    this.map.mark(path);
    this.tree.mark(path);
    this.drawNote();
  }

  drawNote() {
    const { note } = this;
    const near = (title, paths) => paths.length > 0 && h("section", {}, h("h3", {}, title), h("div", { class: "clips" }, paths.map((p) => h("div", { class: "line" }, h("button", { title: p, onclick: () => this.open(p) }, icon("file"), h("span", {}, stem(p)))))));
    const folder = note.path.includes("/") ? note.path.slice(0, note.path.lastIndexOf("/")) : "";
    this.panel.hidden = false;
    fill(this.panel, ...[
      h("header", {}, h("h2", {}, stem(note.path)), h("button", { class: "quiet square", "aria-label": t("Close the note"), onclick: () => this.shut() }, icon("close"))),
      folder && h("p", { class: "dim" }, folder),
      h("div", { class: "row" }, h("button", { class: "button main", onclick: () => this.edit() }, icon("pen"), t("Edit")),
        h("button", { class: "button", onclick: () => { this.app.talk = true; this.app.lay(); this.app.composer.insert(`[[${note.path.slice(0, -3)}]]`); } }, icon("chat"), t("Mention")),
        h("div", { class: "menu-holder" }, h("button", { class: "quiet square", "aria-label": t("More"), "aria-haspopup": "true", "aria-expanded": "false", onclick: (e) => toggleMenu(e.currentTarget, [
          h("a", { href: note.open }, icon("out"), t("Open in Obsidian")),
          h("button", { onclick: () => this.rename() }, icon("pen"), t("Rename or move")),
          h("button", { class: "bad", onclick: () => this.remove() }, icon("trash"), t("Delete")),
        ], { right: true }) }, icon("dots")))),
      note.tags.length > 0 && h("div", { class: "chips" }, note.tags.map((tag) => h("button", { class: "chip", onclick: () => { this.find.value = `#${tag}`; this.search(); } }, `#${tag}`))),
      this.linked(h("article", { class: "body" }, markdown(note.text.replace(/^---\n[\s\S]*?\n---\n?/, "") || t("This note is empty.")))),
      near(t("Links here"), note.back), near(t("Links to"), note.out),
    ].filter(Boolean));
    this.panel.scrollTop = 0;
  }

  /** [[Links]] become buttons. A note that does not exist yet can be made with a click. */
  linked(article) {
    const walk = document.createTreeWalker(article, NodeFilter.SHOW_TEXT);
    const texts = [];
    while (walk.nextNode()) if (walk.currentNode.data.includes("[[") && !walk.currentNode.parentElement.closest("pre, code")) texts.push(walk.currentNode);
    for (const text of texts) {
      const parts = [];
      let last = 0;
      for (const m of text.data.matchAll(WIKI)) {
        const wanted = m[1].trim();
        const path = this.note.out.find((p) => p.slice(0, -3).toLowerCase() === wanted.toLowerCase() || stem(p).toLowerCase() === stem(wanted).toLowerCase());
        parts.push(text.data.slice(last, m.index), h("button", { class: path ? "link" : "link missing", title: path ?? t("This note does not exist yet"), onclick: () => (path ? this.open(path) : this.create(wanted)) }, m[2] ?? wanted));
        last = m.index + m[0].length;
      }
      parts.push(text.data.slice(last));
      text.replaceWith(...parts);
    }
    return article;
  }

  shut() {
    this.now = null;
    this.panel.hidden = true;
    this.map.mark(null);
  }

  // --- writing ---

  edit() {
    const { note } = this;
    this.box = new CodeBox({ save: () => this.keep(), change: () => { this.state.textContent = this.box?.text === this.note.text ? t("Saved") : t("Not saved yet"); } });
    this.box.open(note.text, note.path);
    this.middle.classList.add("writing");
    this.panel.hidden = true;
    this.writer = h("div", { class: "writer" }, h("header", {}, h("b", {}, stem(note.path)), this.state = h("span", { class: "size" }, t("Saved")), h("div", { class: "push" }),
      h("button", { class: "button", onclick: async () => { if (await this.leave()) this.open(note.path); } }, t("Back to the map")), h("button", { class: "button main", onclick: () => this.keep() }, t("Save"))), this.box.el);
    this.middle.append(this.writer);
    this.box.focus();
  }

  keep() {
    const { note } = this;
    const { text } = this.box;
    return this.app.attempt(async () => {
      const now = await call("PUT", "/api/folders/vault/file", { path: note.path, text, seen: note.changed });
      Object.assign(note, { text, changed: now.changed });
      this.state.textContent = t("Saved");
      this.load();
    });
  }

  /** Back to the map; asks when something is not saved. */
  async leave() {
    if (this.box.text !== this.note.text && !(await confirm(t("Close “{name}” without saving?", { name: stem(this.note.path) }), t("What you wrote since the last save is lost."), { go: t("Close it"), keep: t("Keep it open"), close: t("Close") }))) return false;
    this.box = null;
    this.writer.remove();
    this.middle.classList.remove("writing");
    this.map.wake();
    return true;
  }

  async create(start = "") {
    const name = await askText(t("New note"), { label: t("Name, with its folder"), value: start, go: t("Create note"), close: t("Close") });
    if (!name) return;
    const path = name.endsWith(".md") ? name : `${name}.md`;
    await this.app.attempt(async () => {
      await call("PUT", "/api/folders/vault/file", { path, text: `# ${stem(path)}\n\n`, seen: null });
      await this.load();
      await this.open(path);
      this.edit();
    });
  }

  today() {
    return this.app.attempt(async () => {
      const { path } = await post("/api/vault/today");
      await this.load();
      await this.open(path);
    });
  }

  async rename() {
    const { path } = this.note;
    const wanted = await askText(t("Rename or move"), { label: t("Name, with its folder"), value: path.slice(0, -3), go: t("Rename"), close: t("Close") });
    if (!wanted) return;
    const to = wanted.endsWith(".md") ? wanted : `${wanted}.md`;
    if (to === path) return;
    await this.app.attempt(async () => {
      const { mended } = await post("/api/folders/vault/move", { path, to });
      if (mended) toast(t(mended === 1 ? "The links in 1 note were changed with it" : "The links in {n} notes were changed with it", { n: mended }));
      await this.load();
      await this.open(to);
    });
  }

  async remove() {
    const { path } = this.note;
    if (!(await confirm(t("Delete “{name}”?", { name: stem(path) }), t("The note goes to the .trash folder of the vault, as Obsidian does it."), { go: t("Delete"), keep: t("Keep it"), close: t("Close") }))) return;
    await this.app.attempt(async () => {
      await post("/api/folders/vault/bin", { path });
      this.shut();
      await this.load();
    });
  }
}
