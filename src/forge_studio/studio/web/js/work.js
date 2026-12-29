// What a long run shows: the board of Ultra Code, and the goal of the persistent mode.

import { nameOf, tint } from "./agents.js";
import { call, post } from "./api.js";
import { fill, h, icon } from "./dom.js";
import { short, t } from "./i18n.js";
import { BLOW, move, sparks } from "./motion.js";
import { portrait, smith } from "./sprites.js";

const used = (m) => (m ? m.usage.input_tokens + m.usage.output_tokens : 0);
const words = { waiting: "waits for its turn", working: "working", done: "finished", failed: "did not work", skipped: "left out", stopped: "stopped" };

/** What an agent does at this moment, in a few words. */
function doing(message) {
  if (!message) return null;
  const last = message.parts.at(-1);
  if (message.parts.some((p) => p.state === "waiting")) return t("waits for you");
  if (last?.kind === "action" && last.state === "running") return t(last.title);
  if (last?.kind === "text") return last.text.trim().split("\n").at(-1).slice(-90);
  return t("Thinking…");
}

function mark(state) {
  if (state === "working") return h("span", { class: "spin" });
  if (state === "done") return icon("check");
  return h("span", { class: `mark ${state}` }, state === "waiting" ? null : icon("close"));
}

/** Everybody who took part in one run of Ultra Code. `live`: nothing was asked after it. */
export function TeamBoard(app, lead, turns, live, show) {
  const run = live && app.state.run?.conversation === app.chat.id ? app.state.run : null;
  const names = { planner: t("Planner"), builder: t("Programmer"), reviewer: t("Reviewer"), tester: t("Tester"), lead: t("Lead") };
  const rows = [];
  const add = (state, agent, role, title, message) => {
    const now = state === "working" ? doing(message) : message?.problem ? t(message.problem.message) : message?.verdict === "changes" ? t("Asks for changes") : message?.verdict === "approved" ? t("Approved") : t(words[state]);
    rows.push(h("li", { class: `${state} ${tint(agent)}` }, h("button", { disabled: !message, onclick: () => show(message.id) },
      mark(state), state === "working" ? smith(agent, () => (message?.parts.at(-1)?.state === "running" ? "hammer" : "think")) : portrait(agent), h("span", { class: "what" }, h("b", {}, title), h("small", {}, now)),
      h("span", { class: "job" }, names[role]), h("span", { class: "size" }, message ? t("{n} tokens", { n: short(used(message)) }) : ""))));
  };
  const own = new Set(lead.tasks.map((task) => task.message));
  for (const m of turns.slice(0, turns.indexOf(lead) + 1)) add(m.status, m.author, "lead", t("Divide the work"), m);
  for (const task of lead.tasks) add(task.status, task.agent, task.role, task.title, turns.find((m) => m.id === task.message));
  for (const m of turns.slice(turns.indexOf(lead) + 1)) {
    if (own.has(m.id)) continue;
    const title = { reviewer: t("Review {n}", { n: m.round }), tester: t("Tests {n}", { n: m.round }), builder: t("Changes {n}", { n: m.round - 1 }), lead: t("Put it together") }[m.role];
    add(m.status, m.author, m.role, title, m);
  }
  const busy = turns.filter((m) => m.status === "working").length;
  const total = turns.reduce((sum, m) => sum + used(m), 0);
  return h("section", { class: `board${run ? " live" : ""}${run?.paused ? " paused" : ""}`, "aria-label": t("Board of the team") },
    h("header", {}, h("h3", {}, "Ultra Code"), h("span", {}, run?.paused ? t("paused") : run ? t("{n} working", { n: busy }) : t("ended")), h("span", { class: "size" }, t("{n} tokens", { n: short(total) })),
      run && h("button", { class: "button", onclick: () => app.attempt(() => post("/api/run/pause", { paused: !run.paused })) }, icon(run.paused ? "play" : "pause"), run.paused ? t("Go on") : t("Pause")),
      run && h("button", { class: "button", onclick: () => app.attempt(() => post("/api/run/stop")) }, icon("stop"), t("Cancel"))),
    run?.paused && h("p", { class: "dim" }, t("Who is writing finishes the sentence. Nobody uses a tool or begins until you go on.")),
    h("ul", {}, rows));
}

/** The acceptance criteria, before, while and after they are worked on. */
export class GoalCard {
  constructor(app) {
    this.app = app;
    this.el = h("section", { class: "goal", hidden: true, "aria-label": t("Goal") });
    this.goal = null;
  }

  get asks() {
    return this.goal?.status === "question";
  }

  take(id, goal) {
    const opened = this.goal?.status !== goal?.status || this.id !== id;
    const news = this.id === id && this.goal && goal ? { met: this.goal.criteria.map((c) => c.met), over: this.over } : null;
    this.id = id;
    this.goal = goal;
    this.editing = opened ? goal?.status === "draft" : this.editing;
    this.draw();
    if (news && !this.editing) this.cheer(news);
  }

  get over() {
    return ["met", "approved"].includes(this.goal?.status);
  }

  /** Every point that became true is struck into its place, and the goal itself throws many sparks. */
  cheer({ met, over }) {
    [...this.el.querySelectorAll(".criteria li")].forEach((line, i) => {
      if (!this.goal.criteria[i]?.met || met[i]) return;
      const stamp = line.querySelector("i");
      move(stamp, { transform: "scale(2.6) rotate(45deg)", opacity: 0 }, { ms: 360, ease: BLOW, wait: i * 90 });
      setTimeout(() => sparks(stamp, { many: 8, force: 0.5 }), 200 + i * 90);
    });
    if (this.over && !over) sparks(this.el.querySelector("h3"), { many: 46, force: 1.7 });
  }

  send(path, body, method = "POST") {
    return this.app.attempt(() => call(method, `/api/conversations/${this.id}/goal${path}`, body));
  }

  draw() {
    const { goal } = this;
    this.el.hidden = !goal || goal.status === "asking";
    if (this.el.hidden) return void fill(this.el);
    this.el.className = `goal ${goal.status}`;
    if (this.editing) return void this.form();
    const titles = { working: t("Working until all of this is true"), paused: t("Paused"), question: t("A question for you"), limit: t("The limit was reached"), stuck: t("No progress"), met: t("Goal reached"), approved: t("You approved it") };
    const met = goal.criteria.filter((c) => c.met).length;
    const { over } = this;
    const last = goal.rounds.at(-1);
    fill(this.el, h("header", {}, h("h3", {}, titles[goal.status]), h("span", { class: "size" }, t("{n} of {all}", { n: met, all: goal.criteria.length }))),
      goal.reason && h("p", {}, t(goal.reason)),
      goal.question && h("p", { class: "asked" }, goal.question),
      h("ol", { class: "criteria" }, goal.criteria.map((c) => h("li", { class: c.met ? "met" : "" }, h("i", { "aria-hidden": "true" }), h("div", {}, h("b", {}, c.text), c.evidence && h("small", {}, t(c.evidence)))))),
      goal.check && h("details", { class: "goal-check" }, h("summary", {}, h("code", {}, goal.check), " ", last?.check === true ? t("passed after the last round") : last?.check === false ? t("did not pass after the last round") : t("runs after every round")), last && h("pre", {}, [last.check_said, goal.output].filter(Boolean).join("\n\n"))),
      this.course(),
      goal.status === "question" && h("form", { class: "row", onsubmit: (e) => { e.preventDefault(); this.send("/go-on", { answer: e.target.answer.value }); } },
        h("input", { type: "text", name: "answer", required: true, "aria-label": t("Your answer"), placeholder: t("Your answer") }), h("button", { class: "button main" }, t("Answer and go on"))),
      !over && h("div", { class: "row" },
        ["paused", "stuck"].includes(goal.status) && h("button", { class: "button main", onclick: () => this.send("/go-on", {}) }, icon("play"), t("Go on")),
        goal.status !== "working" && h("button", { class: `button${goal.status === "limit" ? " main" : ""}`, onclick: () => { this.editing = true; this.draw(); } }, icon("pen"), t("Change criteria and limits")),
        h("button", { class: "button", onclick: () => this.send("/approve") }, icon("check"), t("Approve as it is")),
        goal.status !== "working" && h("button", { class: "button", onclick: () => this.send("", undefined, "DELETE") }, t("Give up the goal"))));
  }

  /** One column for each round: as many squares as criteria, the true ones lit. */
  course() {
    const { goal } = this;
    const all = goal.criteria.length;
    return h("div", { class: "course" },
      goal.rounds.length > 0 && h("div", { class: "rounds", role: "img", "aria-label": goal.rounds.map((r) => t("Round {n}: {met} of {all}", { n: r.number, met: r.met, all })).join("; ") },
        goal.rounds.map((r) => h("span", { title: `${t("Round {n}: {met} of {all}", { n: r.number, met: r.met, all })}${r.check_said ? `. ${r.check_said}` : ""}` },
          Array.from({ length: all }, (_, i) => h("i", { class: i < r.met ? "met" : "" })).reverse(), h("small", { class: r.check === false ? "failed" : "" }, String(r.number))))),
      h("p", { class: "dim" }, t("{n} of {all} rounds, {used} of {most} tokens", { n: goal.rounds.length, all: goal.max_rounds, used: short(goal.used), most: short(goal.max_tokens) })));
  }

  form() {
    const { goal } = this;
    const fields = h("ol", { class: "criteria-edit" });
    const add = (text = "") => {
      const field = h("textarea", { rows: 1, maxlength: 500, "aria-label": t("Criterion") });
      field.value = text;
      const line = h("li", {}, field, h("button", { type: "button", class: "quiet square", title: t("Remove"), "aria-label": t("Remove the criterion"), onclick: () => line.remove() }, icon("close")));
      fields.append(line);
      return field;
    };
    for (const c of goal.criteria) add(c.text);
    if (!goal.criteria.length) add();
    const count = (name, label, value, min, max, step) => h("label", { class: "field" }, h("span", {}, label), h("input", { type: "number", name, value, min, max, step, required: true }));
    const code = this.app.state.folders.code;
    const again = goal.status !== "draft";
    fill(this.el, h("header", {}, h("h3", {}, t("What has to be true at the end?"))),
      h("p", {}, goal.criteria.length ? t("Change what does not fit. They stop only when somebody else than the builder has seen every point, or when you approve.") : t("No criteria came. Write them yourself.")),
      h("form", { onsubmit: (e) => {
        e.preventDefault();
        const { check, rounds, tokens } = e.target;
        this.send("", { criteria: [...fields.querySelectorAll("textarea")].map((f) => f.value), check: check.value || null, max_rounds: Number(rounds.value), max_tokens: Number(tokens.value) });
      } }, fields, h("button", { type: "button", class: "quiet", onclick: () => add().focus() }, icon("plus"), t("Add a criterion")),
      h("div", { class: "goal-limits" },
        h("label", { class: "field wide" }, h("span", {}, t("Check command (optional)")), h("input", { type: "text", name: "check", value: goal.check ?? "", maxlength: 500, placeholder: "npm test", disabled: !code, spellcheck: "false" }),
          h("small", { class: "dim" }, code ? t("Runs on this computer, in {folder}, after every round. Agents cannot change it.", { folder: code.name }) : t("Open a folder in the area Code to use one."))),
        count("rounds", t("Rounds at most"), goal.max_rounds, 1, 50, 1), count("tokens", t("Tokens at most"), goal.max_tokens, 1000, 100000000, 1000)),
      h("div", { class: "row" }, h("button", { class: "button main" }, icon("play"), again ? t("Save and go on") : t("Confirm and start")),
        again ? h("button", { type: "button", class: "button", onclick: () => { this.editing = false; this.draw(); } }, t("Back")) : h("button", { type: "button", class: "button", onclick: () => this.send("", undefined, "DELETE") }, t("Give up the goal")))));
  }
}
