// The conversation: messages as they are written, tool calls, questions, and the seam beside them.

import { billed, nameOf, readyOnes, tint } from "./agents.js";
import { get, post } from "./api.js";
import { byId, dialog, fill, h, icon, toast } from "./dom.js";
import { tiles } from "./files.js";
import { closed, number, t } from "./i18n.js";
import { markdown } from "./markdown.js";
import { answered, questionCard } from "./questions.js";
import { showReport } from "./report.js";
import { portrait } from "./sprites.js";
import { FixBar, reasonInWords, visible } from "./versions.js";
import { GoalCard, TeamBoard } from "./work.js";

const NEAR_END = 80;
const IDEAS = [
  "Make a village with a well, and a knight who walks through it",
  "Make a coin sound, an 8-bit tune and an explosion effect",
  "Look at the scene and tell me what could be better",
];

export const roleInWords = (message) => ({
  planner: t("planning"), builder: message.round > 1 ? t("building, round {n}", { n: message.round }) : t("building"),
  reviewer: message.round > 1 ? t("reviewing, round {n}", { n: message.round }) : t("reviewing"),
  tester: message.round > 1 ? t("testing, round {n}", { n: message.round }) : t("testing"),
  lead: message.round > 1 ? t("putting it together") : t("leading"),
}[message.role]);

/** Put one event into a list of messages. Says which message and part changed. */
export function follow(messages, event) {
  if (event.kind === "message") {
    const message = structuredClone(event.message); // the conversation and the workshop each keep their own
    const at = messages.findIndex((m) => m.id === message.id);
    if (at < 0) messages.push(message);
    else messages[at] = message;
    return { message };
  }
  if (event.kind === "message_gone") {
    const at = messages.findIndex((m) => m.id === event.message);
    if (at >= 0) messages.splice(at, 1);
    return null;
  }
  const message = messages.find((m) => m.id === event.message);
  if (!message) return null;
  if (event.kind === "text") {
    message.parts[event.part] ??= { kind: "text", text: "" };
    message.parts[event.part].text += event.delta;
  } else if (event.kind === "action") message.parts[event.part] = event.action;
  else if (event.kind === "usage") message.usage = event.usage;
  else if (event.kind === "tasks") message.tasks = event.tasks;
  else return null;
  return { message, part: event.part };
}

export class Chat {
  constructor(app) {
    this.app = app;
    this.box = byId("messages");
    this.seam = byId("seam");
    this.id = null;
    this.messages = [];
    this.views = new Map(); // message id -> { el, parts: [el] }
    this.waiting = null; // events that arrive while a conversation loads
    this.stale = new Set();
    this.goal = new GoalCard(app);
    this.chosen = {}; // of a request with several versions: the one that counts
    this.fix = new FixBar(app, this);
  }

  get shown() {
    return visible(this.messages, this.chosen);
  }

  // --- opening ---

  async open(id) {
    this.waiting = [];
    this.id = id;
    try {
      const found = id ? await get(`/api/conversations/${id}`) : { messages: [], goal: null, chosen: {}, seq: 0 };
      if (this.id !== id) return;
      this.messages = found.messages;
      this.chosen = found.chosen;
      this.fix.open = false;
      this.goal.take(id, found.goal);
      this.render();
      const missed = this.waiting;
      this.waiting = null;
      for (const event of missed) if (event.seq > found.seq) this.take(event);
    } catch (error) {
      this.waiting = null;
      this.id = null;
      this.messages = [];
      this.chosen = {};
      this.goal.take(null, null);
      this.render();
      throw error;
    }
  }

  // --- events ---

  take(event) {
    if (this.waiting) return void this.waiting.push(event);
    if (event.kind === "message" && event.conversation !== this.id) return;
    if (event.kind === "goal") {
      if (event.conversation === this.id) this.keepEnd(() => { this.goal.take(this.id, event.goal); this.fix.draw(); });
      return;
    }
    if (event.kind === "versions") {
      if (event.conversation === this.id) { this.chosen = event.chosen; this.render(); }
      return;
    }
    if (event.kind === "message_gone") {
      follow(this.messages, event);
      return this.render();
    }
    if (event.kind === "run") {
      this.keepEnd(() => this.fix.draw());
      return this.drawBoard();
    }
    const first = !this.messages.length;
    const before = this.asking;
    const changed = follow(this.messages, event);
    if (!changed) return;
    if (event.kind === "message") this.put(changed.message, first);
    else if (event.kind === "text" || event.kind === "action") {
      this.later(changed.message, changed.part);
      if (event.kind === "action") this.drawSeam();
    }
    if (event.kind !== "text") this.drawBoard();
    if (before !== this.asking) {
      this.app.drawRail();
      document.querySelector(".box")?.classList.toggle("asking", this.asking);
    }
  }

  /** Whether an agent waits for a permission. */
  get asking() {
    return this.messages.some((m) => m.status === "working" && m.parts.some((p) => p.state === "waiting"));
  }

  put(message, first) {
    if (first) {
      this.render();
      this.app.composer.draw();
      return;
    }
    if (!this.shown.includes(message)) return;
    this.keepEnd(() => {
      const view = this.view(message);
      const old = this.views.get(message.id);
      if (old) old.el.replaceWith(view.el);
      else this.box.insertBefore(view.el, this.fix.el);
      this.views.set(message.id, view);
    });
    this.drawSeam();
  }

  /** Text arrives in many small pieces; draw each part at most once per frame. */
  later(message, part) {
    this.stale.add(message.id + " " + part);
    if (this.frame) return;
    this.frame = requestAnimationFrame(() => {
      this.frame = 0;
      this.keepEnd(() => {
        for (const key of this.stale) {
          const [id, index] = key.split(" ");
          const found = this.messages.find((m) => m.id === id);
          if (found) this.drawPart(found, Number(index));
        }
      });
      this.stale.clear();
    });
  }

  keepEnd(change) {
    const box = this.box;
    const follow = box.scrollHeight - box.scrollTop - box.clientHeight < NEAR_END;
    change();
    if (follow) box.scrollTop = box.scrollHeight;
  }

  // --- drawing ---

  render() {
    this.views.clear();
    byId("talk").classList.toggle("empty", !this.messages.length);
    if (!this.messages.length) fill(this.box, this.welcome());
    else {
      fill(this.box, ...this.shown.map((m) => {
        const view = this.view(m);
        this.views.set(m.id, view);
        return view.el;
      }), this.fix.el, this.goal.el);
    }
    this.fix.draw();
    this.drawBoard();
    this.box.scrollTop = this.messages.length ? this.box.scrollHeight : 0;
    this.drawSeam();
  }

  welcome() {
    const { app } = this;
    return h("div", { class: "brand" }, icon("anvil"), h("h1", {}, app.area === "home" ? "Forge Studio" : t("What do you want to make?")),
      app.none ? h("button", { class: "button", onclick: () => app.openAccounts() }, t("Connect Claude or ChatGPT"))
        : h("div", { class: "ideas" }, IDEAS.map((idea) => h("button", { onclick: () => app.composer.write(t(idea)) }, t(idea)))));
  }

  view(message) {
    if (message.author === "you") {
      const words = message.parts.filter((p) => p.kind === "text").map((p) => p.text).join("\n");
      const files = tiles(this.app, this.id, message.parts.filter((p) => p.kind === "file"));
      return { el: h("article", { class: "message you", "aria-label": t("You") }, message.fix_of && h("b", { class: "wrong" }, icon("pen"), reasonInWords(message.reason)), words && h("span", {}, words), files), parts: [] };
    }
    const parts = message.parts.map((part) => this.part(part, message.author));
    const holder = h("div", { class: "parts" }, parts);
    const role = roleInWords(message);
    const who = [portrait(message.author), h("b", {}, nameOf(message.author)), role && h("span", { class: "dim" }, message.task ? `${role}: ${message.task}` : role)];
    const about = { class: `message ${tint(message.author)}`, "aria-label": nameOf(message.author) };
    if (this.ofBoard(message)) { // the board shows them all; each opens for the details
      const open = this.views.get(message.id)?.el.open || waits(message);
      const el = h("details", { ...about, class: `${about.class} folded`, open }, h("summary", { class: "who", title: message.model ?? "" }, who), holder, this.ending(message));
      return { el, parts, holder };
    }
    const board = message.tasks?.length ? h("div", { class: "board-place" }) : null;
    const el = h("article", about, h("div", { class: "who", title: message.model ?? "" }, who), holder, board, this.ending(message));
    return { el, parts, holder, board };
  }

  /** The turns between the lead's division of the work and its last word. */
  ofBoard(message) {
    const at = this.messages.indexOf(message);
    const lead = this.messages.findLastIndex((m, i) => i < at && (m.author === "you" || m.tasks?.length));
    return lead >= 0 && this.messages[lead].author !== "you" && message.role !== "lead";
  }

  drawBoard() {
    if (this.boardFrame) return;
    this.boardFrame = requestAnimationFrame(() => {
      this.boardFrame = 0;
      for (const message of this.messages) {
        const place = message.tasks?.length && this.views.get(message.id)?.board;
        if (!place) continue;
        const from = this.messages.indexOf(message);
        const to = this.messages.findIndex((m, i) => i > from && m.author === "you");
        const begun = this.messages.findLastIndex((m, i) => i < from && m.author === "you");
        fill(place, TeamBoard(this.app, message, this.messages.slice(begun + 1, to < 0 ? undefined : to), to < 0, (id) => this.show(id)));
      }
    });
  }

  show(id) {
    const el = this.views.get(id)?.el;
    if (!el) return;
    if (el.tagName === "DETAILS") el.open = true;
    el.scrollIntoView({ block: "start", behavior: "smooth" });
  }

  drawPart(message, index) {
    const view = this.views.get(message.id);
    if (!view) return;
    const fresh = this.part(message.parts[index], message.author);
    const old = view.parts[index];
    if (old === fresh) return; // a question that the user is about to answer
    if (old) {
      if (old.open && fresh.tagName === "DETAILS") fresh.open = true;
      const focus = old.contains(document.activeElement);
      old.replaceWith(fresh);
      if (focus) byId("write")?.focus();
    } else view.holder.append(fresh);
    view.parts[index] = fresh;
    if (waits(message) && view.el.tagName === "DETAILS") view.el.open = true;
    view.el.querySelector(".waiting-text")?.remove();
  }

  part(part, author) {
    if (part.kind === "text") return h("div", { class: "part body" }, markdown(part.text));
    if (part.questions?.length) return part.state === "waiting" ? questionCard(part, author) : answered(part, author);
    if (part.state === "waiting") return this.question(part);
    const mark = part.state === "running" ? h("span", { class: "spin" })
      : part.state === "done" ? icon("check") : h("span", { class: part.state }, icon("close"));
    const words = { failed: t("did not work"), refused: t("not allowed") }[part.state];
    const line = h("details", { class: "part action" },
      h("summary", {}, mark, h("span", {}, t(part.title)), h("b", {}, subject(part)), words && h("span", { class: part.state }, words),
        part.ms !== null && part.ms !== undefined && h("span", { class: "ms" }, `${number(part.ms)} ms`)),
      part.summary && h("p", { class: "said" }, part.summary),
      part.arguments && part.arguments !== "{}" && h("pre", {}, part.arguments));
    if (!part.image) return line;
    const picture = h("button", { class: "picture", "aria-label": t("Enlarge the picture"), onclick: () => enlarge(part) },
      h("img", { src: `/api/images/${part.image}`, alt: t("Preview that the agent rendered"), loading: "lazy" }));
    return h("div", { class: "part action" }, line, picture);
  }

  question(part) {
    const given = read(part);
    const rows = given && Object.entries(given);
    const answer = async (decision, event) => {
      for (const button of event.target.closest(".row").children) button.disabled = true;
      try {
        await post(`/api/approvals/${part.id}`, { decision });
      } catch (error) {
        toast(t(error.message), { bad: true });
      }
      byId("write")?.focus();
    };
    const edits = part.risk === "destructive";
    return h("div", { class: "part ask", role: "group", "aria-label": t("Your permission is needed") },
      h("h3", {}, t("Allow “{what}”?", { what: t(part.title) })),
      rows ? h("dl", {}, rows.map(([name, value]) => [h("dt", {}, t(name.replaceAll("_", " "))),
        h("dd", {}, typeof value === "string" ? value : Array.isArray(value) && value.every((v) => typeof v !== "object") ? value.join(", ") : JSON.stringify(value))]))
        : h("pre", {}, part.arguments),
      h("div", { class: "row" },
        h("button", { class: "button main", onclick: (e) => answer("allow", e) }, t("Allow")),
        edits && h("button", { class: "button", onclick: (e) => answer("allow_edits", e) }, t("Allow all edits in this run")),
        h("button", { class: "button", onclick: (e) => answer("refuse", e) }, t("Don’t allow"))));
  }

  ending(message) {
    if (message.status === "working") return message.parts.length ? null : h("p", { class: "waiting-text" }, t("Thinking…"));
    if (message.status === "stopped") return h("p", { class: "stopped-note" }, t("You stopped it here."));
    if (message.problem) return this.problem(message);
    if (message.verdict === "approved") return h("p", { class: "verdict" }, icon("check"), t("Approved"));
    if (message.verdict === "changes") return h("p", { class: "verdict" }, icon("pen"), t("Asks for changes"));
    if (message.role === "reviewer" && !this.ofBoard(message)) return h("p", { class: "stopped-note" }, t("The review ended without a clear verdict, so the team stopped. You decide what is next."));
    if (!message.parts.length) return h("p", { class: "stopped-note" }, t("No answer came."));
    return null;
  }

  /** Ask again after a failure: the same agent, or another one. */
  async retry(message, agent, event) {
    event.target.closest("button").disabled = true;
    await this.app.attempt(() => post(`/api/conversations/${this.id}/retry`, { message: message.id, agent }));
    event.target.closest("button").disabled = false;
  }

  problem(message) {
    const { problem, author, role } = message;
    if (problem.next) return h("p", { class: "handover" }, icon("infinity"), h("span", {}, closed(t(problem.message)), " ", t("{name} goes on.", { name: nameOf(problem.next) })));
    const endless = this.messages.findLast((m) => m.author === "you")?.to === "infinity" && this.app.state.infinity.allowed;
    const buttons = [];
    const alone = !role && message === this.messages.at(-1); // the team's turns follow each other
    const goesOn = alone && problem.code === "LIMIT_REACHED"; // a limit of the user's own: what was built stays
    if (goesOn) buttons.push(h("button", { class: "button main", onclick: (e) => this.retry(message, endless ? "infinity" : author, e) }, t("Go on")));
    else if (alone && endless) buttons.push(h("button", { class: "button main", onclick: (e) => this.retry(message, "infinity", e) }, t("Try again")),
      h("button", { class: "button", onclick: () => this.app.go("infinity") }, icon("infinity"), t("Open ForgeInfinity")));
    else if (alone && problem.action === "retry") buttons.push(h("button", { class: "button main", onclick: (e) => this.retry(message, author, e) }, t("Try again")));
    if (problem.action === "manage_usage") {
      buttons.push(h("a", { class: "button main", href: "https://chatgpt.com/settings/usage", target: "_blank", rel: "noreferrer noopener" }, t("Manage usage")));
    }
    if (problem.action) buttons.push(h("button", { class: "button", onclick: () => this.app.openAccounts() }, t("Open accounts")));
    const { accounts } = this.app.state;
    // Another account is only ever offered: it can cost money, so the user decides.
    const other = !endless && readyOnes(accounts).find((a) => a !== author && (accounts[a] ?? accounts.providers.find((p) => p.id === a)).reach?.ok !== false);
    if (other) {
      const paid = billed(accounts, other);
      buttons.push(h("button", { class: "button", title: paid ? t("Billed by use, with your API key.") : undefined,
        onclick: (e) => (alone ? this.retry(message, other, e) : this.app.composer.continueWith(other)) },
      alone ? t("Ask {name} instead", { name: nameOf(other) }) : t("Continue with {name}", { name: nameOf(other) }), paid && h("small", { class: "dim" }, t("billed by use"))));
    }
    if (!buttons.length || problem.code === "NO_CONNECTION") buttons.push(h("button", { class: "button", onclick: () => showReport(this.app) }, t("Error report")));
    return h("div", { class: "problem" }, h("p", {}, t(problem.message)), problem.hint && !goesOn && h("p", { class: "dim" }, t(problem.hint)),
      buttons.length > 0 && h("div", { class: "row" }, buttons));
  }

  // --- the seam ---

  drawSeam() {
    const shown = this.shown;
    const turns = shown.slice(shown.findLastIndex((m) => m.author === "you") + 1);
    this.seam.setAttribute("aria-label", t("Turns of the last run"));
    fill(this.seam, ...turns.map((m) => {
      const asking = m.status === "working" && m.parts.some((p) => p.state === "waiting");
      const words = asking ? t("waits for you") : { working: t("working"), done: t("finished"), stopped: t("stopped"), failed: t("failed") }[m.status];
      const label = `${nameOf(m.author)}: ${words}`;
      return h("button", { class: `${tint(m.author)} ${m.status}${asking ? " asking" : ""}`, title: label, "aria-label": label,
        onclick: () => this.views.get(m.id)?.el.scrollIntoView({ block: "start", behavior: "smooth" }) });
    }));
  }
}

const waits = (message) => message.status === "working" && message.parts.some((p) => p.state === "waiting");

/** The arguments, or null when they were shortened and are only good as text. */
function read(part) {
  try {
    return JSON.parse(part.arguments || "{}");
  } catch {
    return null;
  }
}

/** What a tool call is about, in the user's own names. */
export function subject(part) {
  const given = read(part) ?? {};
  const named = given.name ?? given.objects ?? given.names ?? given.object ?? given.target ?? given.material ?? given.project ?? "";
  return typeof named === "string" ? named : Array.isArray(named) ? named.join(", ") : "";
}

function enlarge(part) {
  dialog(t(part.title), h("img", { src: `/api/images/${part.image}`, alt: t("Preview that the agent rendered") }), { size: "picture-view", close: t("Close") });
}
