// The improver: a more detailed prompt to edit, what was added, and questions until it is right.

import { nameOf } from "./agents.js";
import { post } from "./api.js";
import { fill, h, icon } from "./dom.js";
import { t } from "./i18n.js";
import { Interview } from "./questions.js";

export class Better {
  /** `use` gets the prompt that the user chose, or nothing when they keep their own. */
  constructor(app, before, agent, found, use) {
    Object.assign(this, { app, before, agent, use });
    this.said = []; // questions and answers of the rounds before
    this.el = h("section", { class: "better", "aria-label": t("Improved prompt") });
    this.show(found);
  }

  show({ text, changes, questions }) {
    this.asked = questions;
    this.text = h("textarea", { class: "improved", "aria-label": t("The improved prompt, which you can edit"), spellcheck: "false" });
    this.text.value = text;
    this.form = new Interview(questions, { changed: () => this.ready(), finish: () => this.again() });
    this.wish = h("input", { type: "text", maxlength: 2000, "aria-label": t("What should be different?"), placeholder: t("What should be different? For example: larger, and at night"), oninput: () => this.ready(),
      onkeydown: (e) => { if (e.key === "Enter" && !e.isComposing) { e.preventDefault(); if (!this.update.disabled) this.again(); } } });
    this.update = h("button", { class: "button", disabled: true, onclick: () => this.again() }, icon("wand"), t("Improve it again"));
    this.deeper = h("button", { class: "button", onclick: () => this.again(true) }, icon("plus"), t("More detail"));
    fill(this.el,
      h("header", {}, icon("wand"), h("span", {}, t("{name} improved your prompt", { name: nameOf(this.agent) }))),
      h("div", { class: "pages", tabindex: "-1" }, this.text,
        h("div", { class: "beside" },
          changes.length > 0 && h("details", { open: true }, h("summary", {}, t("What was added")), h("ul", {}, changes.map((c) => h("li", {}, c)))),
          h("details", {}, h("summary", {}, t("What you wrote")), h("p", {}, this.before))),
        h("div", { class: "asking" }, h("h3", {}, t("Is it good like this?")),
          questions.length > 0 && h("p", { class: "dim" }, t("Answer what matters to you. What you leave open stays as it is.")), this.form.el, this.wish)),
      h("footer", { class: "row" }, this.update, this.deeper, h("div", { class: "push" }),
        h("button", { class: "button", onclick: () => this.close() }, t("Keep mine")), h("button", { class: "button main", onclick: () => this.close(this.text.value.trim() || this.before) }, t("Use this one"))));
  }

  ready() {
    this.update.disabled = this.busy || !(this.form.answered || this.wish.value.trim());
  }

  close(text) {
    this.gone = true; // an answer that is still on its way has nowhere to go
    this.use(text);
  }

  async again(longer = false) {
    if (this.busy) return;
    this.busy = true;
    const button = longer ? this.deeper : this.update;
    const icons = button.querySelector(".icon");
    const spin = h("span", { class: "spin" });
    icons.replaceWith(spin);
    this.update.disabled = this.deeper.disabled = true;
    const now = this.asked.map(({ question }, i) => ({ question, answer: this.form.answers[i] })).filter((a) => a.answer);
    const found = await this.app.attempt(() => post("/api/improve", {
      text: this.before, agent: this.agent, better: this.text.value, answers: [...this.said, ...now].slice(-20), more: this.wish.value.trim(), longer,
    }));
    this.busy = false;
    if (this.gone) return;
    if (found) {
      this.said.push(...now);
      this.show(found);
      this.text.focus();
      this.text.setSelectionRange(0, 0);
      this.el.querySelector(".pages").scrollTop = 0;
      return;
    }
    spin.replaceWith(icons); // what they answered is still there
    this.deeper.disabled = false;
    this.ready();
  }
}
