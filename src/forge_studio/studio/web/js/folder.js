// Choosing a folder of this computer, and showing what is in it as a tree.

import { call, get } from "./api.js";
import { askText, dialog, fill, h, icon, toggleMenu } from "./dom.js";
import { t } from "./i18n.js";

/** A window that walks through the folders. `which` is "vault" or "code". */
export function chooseFolder(app, which) {
  const { vaults } = app.state.folders;
  const open = async (path) => { if (await app.attempt(() => call("PUT", `/api/folders/${which}`, { path }))) box.close(); };
  const list = h("div", { class: "places" });
  const at = h("input", { type: "text", "aria-label": t("Folder"), placeholder: t("Folder"), spellcheck: "false" });
  const use = h("button", { class: "button main", type: "button", disabled: true, onclick: () => open(at.value.trim()) }, t("Open this folder"));
  const walk = async (path) => {
    const found = await app.attempt(() => get(`/api/places${path ? `?path=${encodeURIComponent(path)}` : ""}`));
    if (!found) return;
    at.value = found.path ?? "";
    use.disabled = !found.path;
    fill(list, ...[
      found.path && h("button", { onclick: () => walk(found.parent) }, icon("undo"), t("One folder up")),
      ...found.folders.map((f) => h("button", { onclick: () => walk(f.path) }, icon("folder"), h("span", {}, f.name))),
      !found.folders.length && h("p", { class: "dim" }, t("There are no folders in here.")),
    ].filter(Boolean));
  };
  const box = dialog(which === "vault" ? t("Which vault?") : t("Which folder?"), h("div", { class: "dialog-body" },
    which === "vault" && vaults.length > 0 && h("div", { class: "known-vaults" }, h("p", { class: "dim" }, t("Obsidian knows these")), vaults.map((v) => h("button", { class: "button", onclick: () => open(v.path) }, icon("vault"), h("span", {}, v.name), h("small", { class: "dim" }, v.path)))),
    h("form", { class: "inline-form", onsubmit: (e) => { e.preventDefault(); walk(at.value.trim()); } }, at, h("button", { class: "button" }, t("Go"))),
    list, h("div", { class: "row end" }, use)), { size: "small", close: t("Close") });
  walk(null);
}

/** Where a file should be. The folder in front of its name stays when one begins to type. */
export async function askPlace(title, { value = "", go }) {
  const typed = await askText(title, { label: t("Name, with its folder"), value, go, close: t("Close"), from: value.lastIndexOf("/") + 1 });
  return typed && typed.replace(/[\\/]+/g, "/").replace(/^\//, "");
}

/** An area without its folder. */
export function askForFolder(app, which, { title, about, picture }) {
  const { vaults } = app.state.folders;
  return h("div", { class: "nothing" }, icon(picture), h("h2", {}, title), h("p", { class: "dim" }, about),
    which === "vault" && vaults.slice(0, 4).map((v) => h("button", { class: "button", title: v.path, onclick: () => app.attempt(() => call("PUT", "/api/folders/vault", { path: v.path })) }, icon("vault"), v.name)),
    h("button", { class: "button main", onclick: () => chooseFolder(app, which) }, icon("folder"), which === "vault" ? t("Choose a vault") : t("Choose a folder")));
}

export class Tree {
  /** `on.open(path)`; `menu(entry)` returns the buttons of an entry. */
  constructor(on) {
    this.on = on;
    this.el = h("div", { class: "tree", role: "tree" });
    this.opened = new Set();
    this.now = null;
  }

  fill(entries) {
    this.children = new Map([["", []]]);
    for (const entry of entries) {
      const at = entry.path.lastIndexOf("/");
      const parent = at < 0 ? "" : entry.path.slice(0, at);
      if (!this.children.has(parent)) this.children.set(parent, []);
      this.children.get(parent).push({ ...entry, name: entry.path.slice(at + 1) });
    }
    for (const list of this.children.values()) list.sort((a, b) => b.folder - a.folder || a.name.localeCompare(b.name, undefined, { numeric: true }));
    this.draw();
  }

  draw() {
    const scroll = this.el.scrollTop;
    const rows = [];
    const add = (path, deep) => {
      for (const entry of this.children.get(path) ?? []) {
        const open = this.opened.has(entry.path);
        const row = h("div", { class: entry.path === this.now ? "tree-row now" : "tree-row", role: "treeitem", "aria-expanded": entry.folder && String(open), "aria-level": String(deep + 1) },
          h("button", { title: entry.path, onclick: () => (entry.folder ? this.flip(entry.path) : this.on.open(entry.path)) }, icon(entry.folder ? (open ? "down" : "right") : "file"), h("span", {}, entry.name)),
          this.on.menu && h("div", { class: "menu-holder" }, h("button", { class: "quiet small-square", "aria-label": t("More for “{name}”", { name: entry.name }), "aria-haspopup": "true", "aria-expanded": "false", onclick: (e) => toggleMenu(e.currentTarget, this.on.menu(entry), { right: true }) }, icon("dots"))));
        row.firstChild.style.paddingLeft = `${8 + deep * 14}px`;
        rows.push(row);
        if (entry.folder && open && rows.length < 4000) add(entry.path, deep + 1);
      }
    };
    add("", 0);
    fill(this.el, ...(rows.length ? rows : [h("p", { class: "dim pad" }, t("This folder is empty."))]));
    this.el.scrollTop = scroll;
  }

  flip(path) {
    if (!this.opened.delete(path)) this.opened.add(path);
    this.draw();
  }

  mark(path) {
    this.now = path;
    for (let at = path?.lastIndexOf("/") ?? -1; at > 0; at = path.lastIndexOf("/", at - 1)) this.opened.add(path.slice(0, at));
    this.draw();
  }
}
