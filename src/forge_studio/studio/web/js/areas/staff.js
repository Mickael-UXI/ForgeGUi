// For moderators and administrators: reports, offers that wait, people, and what was decided.

import { call, get, post } from "../api.js";
import { banner } from "../banners.js";
import { dialog, fill, h, icon, toast, toggleMenu } from "../dom.js";
import { day, hangtag, kinds, moment, portrait, sight, states } from "../goods.js";
import { number, t } from "../i18n.js";

const SEARCH_MS = 300;
const MB = 2 ** 20;

export class Area {
  constructor(app, root) {
    this.app = app;
    this.part = "reports";
    this.numbers = {};
    this.turn = 0;
    root.className = "settings staff";
    root.append(this.nav = h("nav", { "aria-label": t("Moderation") }), this.page = h("div", { class: "page", tabindex: "-1" }));
  }

  get isAdmin() {
    return this.app.state.cloud.person?.role === "admin";
  }

  get parts() {
    return {
      reports: ["flag", t("Reports"), () => this.drawReports(), this.numbers.reports],
      waiting: ["pause", t("Waiting offers"), () => this.drawItems("waiting"), this.numbers.waiting],
      hidden: ["shield", t("Hidden offers"), () => this.drawItems("hidden")],
      people: ["team", t("People"), () => this.drawPeople()],
      log: ["today", t("What was decided"), () => this.drawLog()],
      limits: this.isAdmin && ["gear", t("Limits"), () => this.drawLimits()],
    };
  }

  show(part) {
    if (part) this.part = part;
    return this.draw();
  }

  async draw() {
    if (!this.parts[this.part]) this.part = "reports";
    this.drawNav();
    const turn = ++this.turn;
    fill(this.page, h("p", { class: "market-wait", role: "status" }, h("i", { class: "spin" }), t("Looking …")));
    this.page.scrollTop = 0;
    try {
      this.numbers = await get("/api/staff");
      const page = await this.parts[this.part][2]();
      if (turn !== this.turn) return;
      this.drawNav();
      fill(this.page, h("h2", {}, this.parts[this.part][1]), page);
    } catch (error) {
      if (turn !== this.turn) return;
      fill(this.page, h("div", { class: "nothing", role: "alert" }, h("p", {}, t(error.message)), error.hint && h("p", {}, t(error.hint)), h("button", { class: "button", onclick: () => this.draw() }, t("Try again"))));
    }
  }

  drawNav() {
    fill(this.nav, banner("staff", t("Moderation")), Object.entries(this.parts).filter(([, part]) => part).map(([id, [picture, name, , count]]) => h("button", { "aria-current": id === this.part && "page",
      onclick: () => this.show(id) }, icon(picture), h("span", {}, name), count > 0 && h("b", { class: "count" }, number(count)))));
  }

  /** Do it, say so, and look again. */
  act(work, said) {
    return this.app.attempt(async () => {
      await work();
      toast(said);
      await this.draw();
      return true;
    });
  }

  /** Ask for a reason. `work` gets it. */
  ask(title, { about, label, go, needed = false, more, work, said }) {
    const reason = h("textarea", { class: "box", rows: "3", maxlength: "500", required: needed });
    const box = dialog(title, h("div", { class: "dialog-body" }, h("form", { onsubmit: async (event) => {
      event.preventDefault();
      event.submitter.disabled = true;
      if (await this.act(() => work(reason.value.trim(), new FormData(event.target)), said)) box.close();
      else event.submitter.disabled = false;
    } }, about && h("p", {}, about), more, h("label", { class: "field" }, h("span", {}, label), reason),
    h("div", { class: "row end" }, h("button", { class: "button main" }, go)))), { size: "small", close: t("Close") });
  }

  // --- things ---

  async drawReports() {
    const { reports } = await get("/api/staff/reports");
    if (!reports.length) return h("p", { class: "dim" }, t("No open reports."));
    const why = { stolen: t("It was made by somebody else"), harmful: t("It can do harm"), key: t("It shows a key or a password"), offensive: t("It insults or hurts people"), spam: t("It is advertising or a fraud"), other: t("Something else") };
    return h("ul", { class: "cases" }, reports.map(({ item, comment, by, reports: all }) => h("li", {},
      h("header", {}, h("div", {}, h("h3", {}, comment ? t("A comment of {name}", { name: by.name }) : item.title),
        h("p", { class: "dim" }, comment ? t("At “{name}”", { name: item.title }) : `${kinds()[item.kind][2]}, ${by.name}`), (comment ? comment.hidden : item.status !== "public") && h("p", { class: "bad" }, comment ? t("Hidden") : states()[item.status])),
      h("button", { class: "quiet", onclick: () => this.app.go("market", item.id) }, t("Look at it"), icon("right"))),
      comment && h("blockquote", {}, comment.body),
      h("ul", { class: "complaints" }, all.map((r) => h("li", {}, h("b", {}, why[r.reason]), r.details && h("span", {}, r.details), h("small", {}, `${r.who.name}, ${moment(r.created_at)}`)))),
      h("div", { class: "row" }, comment ? this.commentButtons(comment) : this.itemButtons(item, true),
        !this.isMe(by) && [h("button", { class: "quiet", onclick: () => this.judge(by, "mute") }, t("Mute {name}", { name: by.name })), h("button", { class: "quiet bad", onclick: () => this.judge(by, "ban") }, t("Ban {name}", { name: by.name }))]))));
  }

  commentButtons(comment) {
    const set = (hide, said) => () => this.act(() => post(`/api/staff/comments/${comment.id}`, { hide }), said);
    return [h("button", { class: "button main", onclick: set(true, t("The comment is hidden")) }, comment.hidden ? t("Leave it hidden") : t("Hide the comment")),
      h("button", { class: "button", onclick: set(false, t("The reports are closed")) }, comment.hidden ? t("Show it again") : t("It is fine"))];
  }

  /** `reported`: there are open reports, which a decision closes. */
  itemButtons(item, reported = false) {
    const decide = (decision) => (reason) => post(`/api/staff/items/${item.id}`, { decision, reason });
    const label = t("The owner reads this");
    const hide = h("button", { class: "button", onclick: () => this.ask(t("Hide “{name}”?", { name: item.title }), { about: t("Only its owner and the moderators see it then."), label, go: t("Hide it"), needed: true, work: decide("hide"), said: t("It is hidden") }) }, t("Hide it"));
    const back = h("button", { class: "button", onclick: () => this.ask(t("Give “{name}” back?", { name: item.title }), { about: t("It becomes a draft again, so that its owner can improve it."), label, go: t("Give it back"), needed: true, work: decide("return"), said: t("It is a draft again") }) }, t("Give it back"));
    const now = (decision, text, said, main = true) => h("button", { class: main ? "button main" : "button", onclick: () => this.act(() => decide(decision)(""), said) }, text);
    if (item.status === "public") return [now("keep", t("It is fine"), t("The reports are closed")), hide, back];
    if (item.status === "waiting") return [now("publish", t("Publish"), t("It is public now")), back, hide];
    return [reported && now("keep", t("Leave it hidden"), t("The reports are closed")), now("publish", t("Show it again"), t("It is public now"), false), back];
  }

  async drawItems(status) {
    const { items } = await get(`/api/staff/items/${status}`);
    if (!items.length) return h("p", { class: "dim" }, status === "waiting" ? t("Nothing waits for you.") : t("Nothing is hidden."));
    return [status === "waiting" && h("p", { class: "dim" }, t("Services with an API are only published after a person has looked at them: open the address, and see whether it is what it says.")),
      h("ul", { class: "cases" }, items.map((item) => h("li", { class: "with-sight" }, sight(item), h("div", {},
        h("header", {}, h("div", {}, h("h3", {}, item.title), h("p", { class: "dim" }, `${kinds()[item.kind][2]}, ${item.by.name}`)), hangtag(item.license)),
        item.summary && h("p", {}, item.summary), item.link && h("p", { class: "goods-link" }, item.link), item.note && h("p", { class: "bad" }, t(item.note)),
        h("div", { class: "row" }, this.itemButtons(item), h("button", { class: "quiet", onclick: () => this.app.go("market", item.id) }, t("Look at it"), icon("right")))))))];
  }

  // --- people ---

  async drawPeople() {
    const { people, more } = await this.findPeople(0);
    const search = h("input", { type: "search", value: this.words ?? "", placeholder: t("Search by name"), "aria-label": t("Search by name"), oninput: (e) => {
      this.words = e.target.value.trim();
      clearTimeout(this.timer);
      this.timer = setTimeout(again, SEARCH_MS);
    } });
    const only = h("label", { class: "switch" }, h("input", { type: "checkbox", checked: this.only, onchange: (e) => { this.only = e.target.checked; again(); } }), t("Only banned and muted"));
    const list = h("div");
    const put = (all, further) => fill(list, all.length ? h("ul", { class: "people" }, all.map((p) => this.person(p))) : h("p", { class: "dim" }, t("Nobody was found.")),
      further && h("button", { class: "button further", onclick: () => this.app.attempt(async () => { const next = await this.findPeople(all.length); put([...all, ...next.people], next.more); }) }, t("Show more")));
    const again = () => this.app.attempt(async () => {
      const turn = ++this.asked;
      const found = await this.findPeople(0);
      if (turn === this.asked) put(found.people, found.more);
    });
    this.asked = 0;
    put(people, more);
    return [h("p", { class: "dim" }, t("{n} people have signed in.", { n: number(this.numbers.people ?? 0) })), h("div", { class: "row people-top" }, search, only), list];
  }

  findPeople(skip) {
    return get(`/api/staff/people?${new URLSearchParams({ words: this.words ?? "", only: String(Boolean(this.only)), skip })}`);
  }

  isMe(person) {
    return person.id === this.app.state.cloud.person.id;
  }

  person(person) {
    const me = this.isMe(person);
    const above = person.role === "admin" || (person.role === "moderator" && !this.isAdmin);
    const until = (one) => (one.until ? t("until {when}", { when: moment(one.until) }) : t("without an end"));
    const button = h("button", { class: "quiet square", title: t("What to do"), "aria-label": t("What to do with {name}", { name: person.name }), "aria-expanded": "false", onclick: () => toggleMenu(button, this.choices(person, above), { right: true }) }, icon("dots"));
    return h("li", {}, portrait(person), h("div", {}, h("b", {}, person.name), me && h("span", { class: "dim" }, ` ${t("(you)")}`),
      h("small", {}, [{ admin: t("Administrator"), moderator: t("Moderator") }[person.role], t("Here since {day}", { day: day(person.since) })].filter(Boolean).join(". ")),
      person.infinity && h("small", {}, t("May use ForgeInfinity")),
      person.ban && h("small", { class: "bad" }, `${t("Banned")} ${until(person.ban)}. ${person.ban.reason ?? ""}`),
      person.mute && h("small", { class: "bad" }, `${t("Muted")} ${until(person.mute)}. ${person.mute.reason ?? ""}`)),
    !me && (!above || this.isAdmin) && h("div", { class: "menu-holder" }, button));
  }

  choices(person, above) {
    const end = (what, said) => () => this.act(() => post("/api/staff/judge", { person: person.id, what, days: 0 }), said);
    const role = (name, text) => person.role !== name && h("button", { onclick: () => this.act(() => call("PUT", `/api/staff/people/${person.id}/role`, { role: name }), t("The role is changed")) }, icon("shield"), text);
    return [
      !above && (person.mute ? h("button", { onclick: end("mute", t("{name} can speak again", { name: person.name })) }, icon("chat"), t("End the mute")) : h("button", { onclick: () => this.judge(person, "mute") }, icon("pause"), t("Mute …"))),
      !above && (person.ban ? h("button", { onclick: end("ban", t("{name} can come in again", { name: person.name })) }, icon("undo"), t("End the ban")) : h("button", { onclick: () => this.judge(person, "ban") }, icon("out"), t("Ban …"))),
      this.isAdmin && [!above && h("hr"), role("member", t("Make them a member")), role("moderator", t("Make them a moderator")), role("admin", t("Make them an administrator")),
        person.role !== "admin" && [h("hr"), h("button", { onclick: () => this.act(() => call("PUT", `/api/staff/people/${person.id}/infinity`, { allowed: !person.infinity }),
          person.infinity ? t("{name} can no longer use ForgeInfinity", { name: person.name }) : t("{name} can use ForgeInfinity now", { name: person.name })) },
        icon("infinity"), person.infinity ? t("Take ForgeInfinity away") : t("Let them use ForgeInfinity"))]],
    ].flat(2).filter(Boolean);
  }

  judge(person, what) {
    const ban = what === "ban";
    const times = [["1", t("One day")], ["7", t("One week")], ["30", t("One month")], ["", t("Until somebody ends it")]];
    this.ask(ban ? t("Ban {name}?", { name: person.name }) : t("Mute {name}?", { name: person.name }), {
      about: ban ? t("They are signed out and cannot use the app. What they offered is not shown.") : t("They can look and download, but not offer, comment or change anything."),
      label: t("The reason, which they read"), go: ban ? t("Ban") : t("Mute"), needed: true,
      more: h("fieldset", { class: "choice" }, h("legend", {}, t("How long?")), times.map(([days, name], i) => h("label", {}, h("input", { type: "radio", name: "days", value: days, checked: i === 1 }), h("span", {}, name)))),
      work: (reason, form) => post("/api/staff/judge", { person: person.id, what, reason, days: form.get("days") ? Number(form.get("days")) : null }),
      said: ban ? t("{name} is banned", { name: person.name }) : t("{name} is muted", { name: person.name }),
    });
  }

  // --- what was decided ---

  async drawLog(skip = 0) {
    const { lines, more } = await get(`/api/staff/log?skip=${skip}`);
    if (!lines.length && !skip) return h("p", { class: "dim" }, t("Nothing was decided yet."));
    const words = { ban: t("banned"), unban: t("ended the ban of"), mute: t("muted"), unmute: t("ended the mute of"), role: t("gave a role to"), publish: t("published an offer of"), hide: t("hid an offer of"),
      "give infinity": t("gave ForgeInfinity to"), "take infinity": t("took ForgeInfinity from"), "require version": t("changed which versions work"), return: t("gave back an offer of"), keep: t("closed the reports about an offer of"), "hide comment": t("hid a comment of"), "show comment": t("showed a comment of") };
    const roles = { member: t("Member"), moderator: t("Moderator"), admin: t("Administrator") };
    const reason = (line) => (line.reason === "reports" ? t("Reported by several people") : line.action === "role" ? roles[line.reason] : line.action === "require version" ? (line.reason ? t("From {v} on", { v: line.reason }) : t("All of them")) : line.reason);
    const row = (line) => h("tr", {}, h("td", {}, h("time", { datetime: line.at }, moment(line.at))),
      h("td", {}, h("b", {}, line.actor || t("The app")), ` ${words[line.action] ?? line.action} `, line.action !== "require version" && h("b", {}, line.subject || t("somebody who left")), line.until && line.until !== "infinity" && ["ban", "mute"].includes(line.action) && ` ${t("until {when}", { when: moment(line.until) })}`),
      h("td", {}, reason(line)), h("td", {}, line.item && h("button", { class: "quiet small-square", title: t("Look at it"), "aria-label": t("Look at it"), onclick: () => this.app.go("market", line.item) }, icon("right"))));
    const body = h("tbody", {}, lines.map(row));
    const button = more && h("button", { class: "button further", onclick: () => this.app.attempt(async () => {
      const next = await get(`/api/staff/log?skip=${body.childElementCount}`);
      body.append(...next.lines.map(row));
      button.hidden = !next.more;
    }) }, t("Show more"));
    return [h("table", { class: "record" }, h("thead", {}, h("tr", {}, [t("When"), t("What"), t("Reason"), ""].map((name) => h("th", {}, name)))), body), button];
  }

  // --- limits ---

  async drawLimits() {
    const [limits, versions] = await Promise.all([get("/api/market/limits"), get("/api/staff/version")]);
    const rows = {
      file_bytes: [t("Largest file"), "MB", MB, 1, 50], item_files: [t("Files of one offer"), "", 1, 1, 40], person_bytes: [t("Space of one person"), "MB", MB, 0, 1_000_000],
      reports_to_hide: [t("Reports that hide an offer"), "", 1, 1, 50], day_tokens: [t("Tokens of one person a day"), "", 1, 0, 1e12], day_tokens_all: [t("Tokens of all together a day"), "", 1, 0, 1e12],
      answer_tokens: [t("Tokens of one answer"), "", 1, 256, 64_000], minute_requests: [t("Questions a minute"), "", 1, 1, 120],
    };
    const save = (event) => {
      event.preventDefault();
      const form = new FormData(event.target);
      this.act(() => call("PUT", "/api/staff/limits", Object.fromEntries(Object.entries(rows).map(([id, [, , unit]]) => [id, Math.round(Number(form.get(id)) * unit)]))), t("The limits are saved"));
    };
    return [h("p", { class: "dim" }, t("They hold for everybody from now on. The token limits are for the AI that your server pays for.")),
      h("form", { class: "limits-form", onsubmit: save }, Object.entries(rows).map(([id, [name, unit, size, min, max]]) => h("label", { class: "field" }, h("span", {}, name, unit && ` (${unit})`),
        h("input", { type: "number", name: id, value: String(Math.round(limits[id] / size)), min: String(min), max: String(max), step: "1", required: true }))),
      h("div", {}, h("button", { class: "button main" }, t("Save")))), this.drawVersions(versions)];
  }

  /** Which versions of the app still work. */
  drawVersions({ oldest, newest }) {
    const require = (version) => this.act(() => call("PUT", "/api/staff/version", { version }),
      version ? t("Versions before {v} ask for the update now", { v: version }) : t("Every version works again"));
    const write = (event) => {
      event.preventDefault();
      require(new FormData(event.target).get("version").trim());
    };
    return h("section", { class: "folder" }, h("h3", {}, t("Old versions")),
      h("p", { class: "dim" }, t("An older version than this one opens only a page that asks for the update. Whoever is working finishes first: it holds from the next start.")),
      h("p", {}, oldest ? t("Works from version {v} on.", { v: oldest }) : t("Every version works."), " ",
        newest ? t("The newest published version is {v}.", { v: newest }) : t("No published version was found on GitHub.")),
      h("form", { class: "versions-form", onsubmit: write },
        h("label", { class: "field" }, h("span", {}, t("Oldest version that works")),
          h("input", { type: "text", name: "version", value: oldest, placeholder: newest ?? "", pattern: "\\d+(\\.\\d+){1,3}", required: true, autocomplete: "off", spellcheck: "false" })),
        h("button", { class: "button main" }, t("Require this version")),
        newest && oldest !== newest && h("button", { class: "button", type: "button", onclick: () => require(newest) }, t("Only the newest")),
        oldest && h("button", { class: "button", type: "button", onclick: () => require("") }, t("Let every version work"))));
  }
}
