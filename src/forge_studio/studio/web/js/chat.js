// The conversation: messages as they are written, tool calls, questions, and the seam beside them.

import { get, post } from "./api.js";
import { byId, dialog, h, icon, toast } from "./dom.js";
import { markdown } from "./markdown.js";
import { t } from "./i18n.js";

export const AGENTS = { claude: "Claude", chatgpt: "ChatGPT" };
const NEAR_END = 80;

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
  }

  // --- opening ---

  async open(id) {
    this.waiting = [];
    this.id = id;
    try {
      const found = id ? await get(`/api/conversations/${id}`) : { messages: [], seq: 0 };
      if (this.id !== id) return;
      this.messages = found.messages;
      this.render();
      const missed = this.waiting;
      this.waiting = null;
      for (const event of missed) if (event.seq > found.seq) this.take(event);
    } catch (error) {
      this.waiting = null;
      this.id = null;
      this.messages = [];
      this.render();
      throw error;
    }
  }

  // --- events ---

  take(event) {
    if (this.waiting) return void this.waiting.push(event);
    if (event.kind === "message") {
      if (event.conversation === this.id) this.put(event.message);
      return;
    }
    const message = this.messages.find((m) => m.id === event.message);
    if (!message) return;
    if (event.kind === "text") {
      message.parts[event.part] ??= { kind: "text", text: "" };
      message.parts[event.part].text += event.delta;
      this.later(message, event.part);
    } else if (event.kind === "action") {
      message.parts[event.part] = event.action;
      this.later(message, event.part);
      this.drawSeam();
    } else if (event.kind === "usage") message.usage = event.usage;
  }

  put(message) {
    const at = this.messages.findIndex((m) => m.id === message.id);
    if (at < 0) this.messages.push(message);
    else this.messages[at] = message;
    this.keepEnd(() => {
      const view = this.view(message);
      const old = this.views.get(message.id);
      if (old) old.el.replaceWith(view.el);
      else {
        this.box.querySelector(".welcome")?.remove();
        this.box.append(view.el);
      }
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
    if (!this.messages.length) this.box.replaceChildren(this.app.welcome());
    else {
      this.box.replaceChildren(...this.messages.map((m) => {
        const view = this.view(m);
        this.views.set(m.id, view);
        return view.el;
      }));
    }
    this.box.scrollTop = this.messages.length ? this.box.scrollHeight : 0;
    this.drawSeam();
  }

  view(message) {
    if (message.author === "you") {
      return { el: h("article", { class: "message you", "aria-label": t("You") }, message.parts.map((p) => p.text).join("\n")), parts: [] };
    }
    const parts = message.parts.map((part) => this.part(part));
    const holder = h("div", { class: "parts" }, parts);
    const role = { planner: t("planning"), builder: message.round > 1 ? t("building, round {n}", { n: message.round }) : t("building"),
      reviewer: message.round > 1 ? t("reviewing, round {n}", { n: message.round }) : t("reviewing") }[message.role];
    const el = h("article", { class: `message ${message.author}`, "aria-label": AGENTS[message.author] },
      h("div", { class: "who", title: message.model ?? "" }, h("b", {}, AGENTS[message.author]), role && h("span", { class: "dim" }, role)),
      holder, this.ending(message));
    return { el, parts, holder };
  }

  drawPart(message, index) {
    const view = this.views.get(message.id);
    if (!view) return;
    const fresh = this.part(message.parts[index]);
    const old = view.parts[index];
    if (old) {
      if (old.open && fresh.tagName === "DETAILS") fresh.open = true;
      const focus = old.contains(document.activeElement);
      old.replaceWith(fresh);
      if (focus) byId("write")?.focus();
    } else view.holder.append(fresh);
    view.parts[index] = fresh;
    view.el.querySelector(".waiting-text")?.remove();
  }

  part(part) {
    if (part.kind === "text") return h("div", { class: "part body" }, markdown(part.text));
    if (part.state === "waiting") return this.question(part);
    const mark = part.state === "running" ? h("span", { class: "spin" })
      : part.state === "done" ? icon("check") : h("span", { class: part.state }, icon("close"));
    const words = { failed: t("did not work"), refused: t("not allowed") }[part.state];
    const line = h("details", { class: "part action" },
      h("summary", {}, mark, h("span", {}, t(part.title)), h("b", {}, subject(part)), words && h("span", { class: part.state }, words)),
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
    if (message.role === "reviewer") return h("p", { class: "stopped-note" }, t("The review ended without a clear verdict, so the team stopped. You decide what is next."));
    if (!message.parts.length) return h("p", { class: "stopped-note" }, t("No answer came."));
    return null;
  }

  problem({ problem, author }) {
    const buttons = [];
    if (problem.action === "manage_usage") {
      buttons.push(h("a", { class: "button main", href: "https://chatgpt.com/settings/usage", target: "_blank", rel: "noreferrer noopener" }, t("Manage usage")));
    }
    if (problem.action) buttons.push(h("button", { class: "button", onclick: () => this.app.openAccounts() }, t("Open accounts")));
    const other = author === "claude" ? "chatgpt" : "claude";
    if (this.app.state.accounts[other].ready) {
      buttons.push(h("button", { class: "button", onclick: () => this.app.continueWith(other) }, t("Continue with {name}", { name: AGENTS[other] })));
    }
    return h("div", { class: "problem" }, h("p", {}, t(problem.message)), problem.hint && h("p", { class: "dim" }, t(problem.hint)),
      buttons.length > 0 && h("div", { class: "row" }, buttons));
  }

  // --- the seam ---

  drawSeam() {
    const last = this.messages.findLastIndex((m) => m.author === "you");
    const turns = this.messages.slice(last + 1);
    this.seam.setAttribute("aria-label", t("Turns of the last run"));
    this.seam.replaceChildren(...turns.map((m) => {
      const asking = m.status === "working" && m.parts.some((p) => p.state === "waiting");
      const words = asking ? t("waits for you") : { working: t("working"), done: t("finished"), stopped: t("stopped"), failed: t("failed") }[m.status];
      const label = `${AGENTS[m.author]}: ${words}`;
      return h("button", { class: `${m.author} ${m.status}${asking ? " asking" : ""}`, title: label, "aria-label": label,
        onclick: () => this.views.get(m.id)?.el.scrollIntoView({ block: "start", behavior: "smooth" }) });
    }));
  }
}

/** The arguments, or null when they were shortened and are only good as text. */
function read(part) {
  try {
    return JSON.parse(part.arguments || "{}");
  } catch {
    return null;
  }
}

/** What a tool call is about, in the user's own names. */
function subject(part) {
  const given = read(part) ?? {};
  const named = given.name ?? given.objects ?? given.names ?? given.object ?? given.target ?? given.material ?? given.project ?? "";
  return typeof named === "string" ? named : Array.isArray(named) ? named.join(", ") : "";
}

function enlarge(part) {
  dialog(t(part.title), h("img", { src: `/api/images/${part.image}`, alt: t("Preview that the agent rendered") }), { size: "picture-view", close: t("Close") });
}
