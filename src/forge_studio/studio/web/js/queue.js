// The requests that wait in line until the agents are free, above the message box.

import { call, post } from "./api.js";
import { fill, h, icon } from "./dom.js";
import { t } from "./i18n.js";
import { BLOW, leave, move, slide } from "./motion.js";

export class Queue {
  constructor(app) {
    this.app = app;
    this.rows = new Map(); // id -> li: a request keeps its row, so that it can move up
    this.head = h("div", { class: "queue-head" });
    this.list = h("ol");
    this.root = h("section", { class: "queue", "aria-label": t("Requests in line"), hidden: true }, this.head, this.list);
  }

  draw() {
    const { waiting, held, why } = this.app.state.line;
    this.root.hidden = !waiting.length;
    this.root.classList.toggle("held", held);
    fill(this.head, icon(held ? "pause" : "today"),
      h("span", {}, held ? t("These requests wait for you. {why}", { why: t(why) }) : t("Next, one after the other")),
      held && !this.app.state.run && h("button", { class: "button", onclick: () => this.app.attempt(() => post("/api/line/go")) }, t("Go on")));
    for (const [id, row] of this.rows) {
      if (waiting.some((one) => one.id === id)) continue;
      this.rows.delete(id);
      leave(row, { opacity: 0, transform: "translateX(18px)" }, () => this.closeUp(row));
    }
    for (const one of waiting) { // new ones only ever come to the end
      if (!this.rows.has(one.id)) {
        const row = this.row(one);
        this.rows.set(one.id, row);
        this.list.append(row);
        move(row, { opacity: 0, transform: "translateY(12px) scale(.96)" }, { ms: 260, ease: BLOW });
      }
      const elsewhere = one.conversation !== this.app.chat.id;
      const where = this.rows.get(one.id).querySelector(".where");
      where.hidden = !elsewhere;
      where.textContent = where.title = this.app.state.conversations.find((c) => c.id === one.conversation)?.title || one.title;
    }
  }

  /** The row is gone, and those behind it move up. */
  closeUp(row) {
    const rest = [...this.rows.values()];
    const were = rest.map((one) => one.getBoundingClientRect());
    row.remove();
    rest.forEach((one, i) => slide(one, were[i], { ms: 220 }));
  }

  row(one) {
    const words = one.text || one.files.join(", ");
    return h("li", {}, h("span", { title: words }, words), h("small", { class: "where" }),
      one.files.length > 0 && one.text && h("small", { title: one.files.join("\n") }, icon("file"), one.files.length),
      h("button", { class: "quiet small-square", title: t("Take out"), "aria-label": t("Take out"),
        onclick: () => this.app.attempt(() => call("DELETE", `/api/line/${one.id}`)) }, icon("close")));
  }
}
