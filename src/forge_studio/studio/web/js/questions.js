// Questions with ready answers: an agent asks them in the conversation, and the improver under a prompt.

import { nameOf } from "./agents.js";
import { post } from "./api.js";
import { byId, h, icon, toast } from "./dom.js";
import { t } from "./i18n.js";

let count = 0; // names of the groups of options have to differ on the whole page

/** The questions as a form. `changed` hears of each choice, `finish` of Enter after the last one. */
export class Interview {
  constructor(questions, { changed = () => {}, finish = () => {} } = {}) {
    this.finish = finish;
    this.rows = questions.map((asked) => this.row(asked, changed));
    this.el = h("div", { class: "interview" }, this.rows.map((row) => row.el));
  }

  row({ question, options, many }, changed) {
    count += 1;
    let chosen = null; // of a question with one answer, which can be taken back with a second click
    const choose = () => { chosen = choices.find((c) => c.checked); changed(); };
    const choices = options.map((text) => h("input", { type: many ? "checkbox" : "radio", name: `answer-${count}`, value: text, onchange: choose,
      onclick: (e) => { if (!many && chosen === e.target) { e.target.checked = false; choose(); } } }));
    const own = h("input", { type: "text", maxlength: 1000, placeholder: options.length ? t("Or in your own words") : t("Your answer"), "aria-label": t("Your own answer to: {question}", { question }), oninput: changed,
      onkeydown: (e) => { if (e.key === "Enter" && !e.isComposing) { e.preventDefault(); this.next(); } } });
    const el = h("fieldset", {}, h("legend", {}, question),
      options.length > 0 && h("div", { class: "options" }, choices.map((choice, i) => h("label", { class: "option" }, choice, h("span", {}, options[i])))), own);
    const answer = () => [...choices.filter((c) => c.checked).map((c) => c.value), own.value.trim()].filter(Boolean).join("; ");
    return { el, own, answer };
  }

  get answers() {
    return this.rows.map((row) => row.answer());
  }

  get answered() {
    return this.answers.some(Boolean);
  }

  next() {
    const open = this.rows.find((row) => !row.answer());
    if (open) open.own.focus();
    else this.finish();
  }
}

/** The card with which an agent asks in the conversation. It is kept while the user fills it in. */
const cards = new Map();

export function questionCard(part, author) {
  if (cards.has(part.id)) return cards.get(part.id);
  const name = nameOf(author);
  const give = async (answers) => {
    for (const el of card.querySelectorAll("button, input")) el.disabled = true;
    try {
      await post(`/api/questions/${part.id}`, { answers });
      cards.delete(part.id);
    } catch (error) {
      for (const el of card.querySelectorAll("button, input")) el.disabled = false;
      ready();
      toast(t(error.message), { bad: true });
      return;
    }
    byId("write")?.focus();
  };
  const send = h("button", { class: "button main", disabled: true, onclick: () => give(form.answers) }, t("Answer"));
  const ready = () => { send.disabled = !form.answered; };
  const form = new Interview(part.questions, { changed: ready, finish: () => give(form.answers) });
  const card = h("div", { class: "part ask", role: "group", "aria-label": t("{name} asks you", { name }) },
    h("h3", {}, icon("help"), t("{name} asks you", { name })), form.el,
    h("div", { class: "row" }, send, h("button", { class: "button", onclick: () => give(part.questions.map(() => "")) }, t("Decide for me")),
      h("span", { class: "dim" }, t("What you leave open, {name} decides.", { name }))));
  cards.set(part.id, card);
  return card;
}

/** What was asked and answered, once it is over. */
export function answered(part, author) {
  cards.delete(part.id);
  if (!part.answers.length) return h("p", { class: "part asked dim" }, icon("help"), t(part.summary || "Stopped before you answered."));
  return h("dl", { class: "part asked", "aria-label": t("Your answers") }, part.questions.map((q, i) => h("div", {},
    h("dt", {}, q.question), h("dd", { class: part.answers[i] ? "" : "dim" }, part.answers[i] || t("Left to {name}", { name: nameOf(author) })))));
}
