// The open conversations as tabs, and the menu with all of them.

import { call } from "./api.js";
import { askText, byId, confirm, fill, h, icon, toggleMenu } from "./dom.js";
import { t } from "./i18n.js";
import { BLOW, move, slide } from "./motion.js";

export class Tabs {
  constructor(app) {
    this.app = app;
    const { preferences, conversations } = app.state;
    const known = new Set(conversations.map((c) => c.id));
    this.open = preferences.tabs.filter((id) => known.has(id));
    if (!this.open.length && conversations[0]) this.open = [conversations[0].id];
  }

  get now() {
    return this.app.chat.id;
  }

  add(id) {
    if (id && !this.open.includes(id)) {
      this.open.push(id);
      if (this.open.length > 40) this.open.shift();
      this.keep();
    }
    this.draw();
  }

  keep() {
    this.app.state.preferences.tabs = this.open;
    this.app.attempt(() => call("PUT", "/api/tabs", { tabs: this.open }));
  }

  /** Close the tab. The conversation itself stays. */
  close(id) {
    const at = this.open.indexOf(id);
    if (at >= 0) {
      this.open.splice(at, 1);
      this.keep();
    }
    if (this.now === id) this.show(this.open[at] ?? this.open[at - 1] ?? null);
    else this.draw();
  }

  show(id) {
    return this.app.attempt(() => this.app.open(id));
  }

  title(id) {
    return this.app.state.conversations.find((c) => c.id === id)?.title || t("New conversation");
  }

  draw() {
    const { app } = this;
    const were = new Map([...byId("tabs").querySelectorAll(".tab")].map((el) => [el.dataset.id, el.getBoundingClientRect()]));
    const mark = byId("tabs").querySelector(".tab .here")?.getBoundingClientRect();
    const tab = (id) => h("div", { class: id === this.now ? "tab now" : "tab", "data-id": id },
      h("button", { title: this.title(id), "aria-current": id === this.now && "true", onclick: () => this.show(id) }, icon("chat"), h("span", {}, this.title(id))),
      h("button", { title: t("Close the tab"), "aria-label": t("Close “{name}”", { name: this.title(id) }), onclick: () => this.close(id) }, icon("close")), id === this.now && h("i", { class: "here" }));
    fill(byId("tabs"), !app.railOpen && app.fold,
      h("div", { class: "menu-holder" }, h("button", { class: "quiet square", title: t("All conversations"), "aria-label": t("All conversations"), "aria-haspopup": "true", "aria-expanded": "false",
        onclick: (e) => this.menu(e.currentTarget) }, icon("dots"))),
      h("div", { class: "tab-list" }, this.open.map(tab),
        this.now === null && h("div", { class: "tab now", "data-id": "" }, h("button", { "aria-current": "true", onclick: () => byId("write")?.focus() }, icon("chat"), h("span", {}, t("New conversation"))),
          this.open.length > 0 && h("button", { "aria-label": t("Close the tab"), title: t("Close the tab"), onclick: () => this.show(this.open.at(-1)) }, icon("close")), h("i", { class: "here" }))),
      h("button", { class: "quiet square", title: t("New conversation"), "aria-label": t("New conversation"), onclick: () => this.fresh() }, icon("plus")),
      h("div", { class: "push" }),
      app.canSplit && h("button", { class: "quiet square", title: t("Conversation beside the area"), "aria-label": t("Conversation beside the area"), "aria-pressed": String(app.talk),
        onclick: () => { app.talk = !app.talk; app.lay(); this.draw(); } }, icon("side")) || "");
    byId("tabs").querySelector(".tab.now")?.scrollIntoView({ block: "nearest", inline: "nearest" });
    if (were.size) this.settle(were, mark);
  }

  /** New tabs grow, the others make room, and the mark glides to the one that is open. */
  settle(were, mark) {
    for (const el of byId("tabs").querySelectorAll(".tab")) {
      const was = were.get(el.dataset.id);
      if (was) slide(el, was);
      else move(el, { opacity: 0, transform: "scale(.7)" }, { ms: 260, ease: BLOW });
    }
    slide(byId("tabs").querySelector(".tab .here"), mark, { ms: 280, ease: BLOW });
  }

  fresh() {
    this.show(null).then(() => {
      if (!this.app.canSplit) this.app.go("home");
      byId("write")?.focus();
    });
  }

  menu(button) {
    const all = this.app.state.conversations;
    const lines = (words) => all.filter((c) => c.title.toLowerCase().includes(words)).slice(0, 80).map((c) => h("div", { class: "line" },
      h("button", { "aria-current": c.id === this.now && "true", onclick: () => { this.show(c.id); if (!this.app.canSplit) this.app.go("home"); } }, h("span", {}, c.title || t("New conversation"))),
      h("button", { class: "quiet square", title: t("Rename"), "aria-label": t("Rename “{name}”", { name: c.title }), onclick: () => this.rename(c) }, icon("pen")),
      h("button", { class: "quiet square", title: t("Delete"), "aria-label": t("Delete “{name}”", { name: c.title }), onclick: () => this.remove(c) }, icon("trash"))));
    toggleMenu(button, all.length ? lines("") : [h("p", {}, t("Your conversations will be listed here."))],
      { find: all.length > 6 && lines, hint: t("Search the conversations") });
  }

  async rename(c) {
    const title = await askText(t("Rename the conversation"), { label: t("Name"), value: c.title, go: t("Rename"), close: t("Close") });
    if (title) this.app.attempt(() => call("PATCH", `/api/conversations/${c.id}`, { title }));
  }

  async remove(c) {
    const yes = await confirm(t("Delete “{name}”?", { name: c.title }), t("The messages and their pictures are deleted. Your 3D project stays as it is."),
      { go: t("Delete"), keep: t("Keep it"), close: t("Close") });
    if (yes) this.app.attempt(() => call("DELETE", `/api/conversations/${c.id}`));
  }
}
