// The message box: who answers, with which model, what to mention, and the improver.

import { MOST_RIVALS, VENDORS, answersNow, isReady, members, nameOf, readyOnes, rivals, teamInWords, tint } from "./agents.js";
import { get, post } from "./api.js";
import { Better } from "./better.js";
import { byId, fill, h, icon, menuIn, toggleMenu } from "./dom.js";
import { t } from "./i18n.js";
import { Files } from "./files.js";
import { Meter, brainPicture, levelName } from "./meter.js";
import { BLOW, move, sparks } from "./motion.js";
import { Queue } from "./queue.js";
import { ember, still } from "./sprites.js";

const MODES = {
  talk: { icon: "chat", name: "Direct", about: "They answer once. The team plans, builds and reviews." },
  ask: { icon: "help", name: "Ask first", about: "They ask you a few questions, show a plan and build after your yes." },
  ultra: { icon: "bolt", name: "Ultra Code", about: "One agent divides the work, several do it at the same time, two others check it." },
  goal: { icon: "flag", name: "Persistent", about: "You confirm what has to be true. They work and check until it is." },
};
const MOST = { side: 180, home: 240 };
const STEP = 6; // pixels of a step of the small walkers

export class Composer {
  constructor(app) {
    this.app = app;
    this.improved = h("div"); // stays when the box is drawn again, because the user writes in it
    this.root = h("div");
    this.queue = new Queue(app);
    fill(byId("composer"), this.improved, this.queue.root, this.root);
    this.models = {}; // agent and connection -> list
    this.chosen = null;
    this.sitters = [];
    this.walks = { left: { x: 0, to: 0, rest: 20 }, right: { x: 0, to: 0, rest: 34 } }; // along the edge of the box
    this.cheer = 0;
    this.mode = "talk";
    this.files = new Files(app);
    this.way = Promise.resolve(); // of the messages that are being sent, one after the other
    this.owed = false; // a drawing that waits until the menu is closed
    addEventListener("menuclosed", () => this.owed && this.draw());
    setInterval(() => this.moveSitters(), 260);
  }

  get to() {
    const { accounts } = this.app.state;
    if (this.chosen) return this.chosen;
    if (accounts.claude.ready && accounts.chatgpt.ready) return "team";
    return readyOnes(accounts)[0] ?? "claude";
  }

  choose(to) {
    this.chosen = to;
    if (to === "duel") this.duelBetween(rivals(this.app.state));
    this.draw();
    byId("write").focus();
  }

  duelBetween(agents) {
    if (String(agents) !== String(this.app.state.preferences.duel.rivals)) this.app.prefer({ duel: { rivals: agents } });
  }

  get text() {
    return byId("write")?.value ?? "";
  }

  write(text) {
    const box = byId("write");
    box.value = text;
    this.grow();
    box.focus();
    box.setSelectionRange(text.length, text.length);
  }

  /** Put words where the cursor is, with a space before them when one is needed. */
  insert(words) {
    const box = byId("write");
    const [from, to] = [box.selectionStart, box.selectionEnd];
    const before = box.value.slice(0, from).replace(/@$/, "");
    const text = `${before}${before && !/\s$/.test(before) ? " " : ""}${words} `;
    box.value = text + box.value.slice(to);
    this.grow();
    box.focus();
    box.setSelectionRange(text.length, text.length);
  }

  // --- drawing ---

  draw() {
    this.queue.draw();
    this.owed = menuIn(this.root); // news from the server must not take a menu out of the user's hand
    if (this.owed) return;
    const old = byId("write");
    const text = old?.value ?? "";
    const focused = document.activeElement === old && old;
    const at = focused ? [old.selectionStart, old.selectionEnd] : null;
    const { run } = this.app.state;
    const alone = this.app.area === "home";
    const empty = !this.app.chat.messages.length;
    const write = h("textarea", { id: "write", rows: "1", "aria-label": t("Message"),
      placeholder: empty ? t("Describe what to make. @ mentions something, Enter sends.") : t("Describe what to make or change"),
      oninput: () => this.typed(),
      onkeydown: (e) => { if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); this.send(); } } });
    write.value = text;
    const who = run ? members(run.to, this.app.state) : [];
    const heat = !run || run.paused ? "box" : who.length > 1 ? "box hot" : `box hot by-${tint(who[0])}`;
    this.sitters = alone && empty ? ["left", "right"].map((side) => {
      const canvas = h("canvas", { class: `sitter ${side}`, width: 66, height: 60, "aria-hidden": "true" });
      return { side, canvas };
    }) : [];
    fill(this.root, ...[
      h("div", { class: `${heat}${this.app.chat.asking ? " asking" : ""}` }, this.sitters.map((s) => s.canvas), this.files.row, write,
        h("div", { class: "bar-row" },
          h("div", { class: "menu-holder" }, this.plus = h("button", { class: "quiet square", title: t("Attach or mention"), "aria-label": t("Attach or mention"), "aria-haspopup": "true", "aria-expanded": "false",
            onclick: (e) => this.mentions(e.currentTarget, true) }, icon("plus"))),
          this.whoButton(), this.modelButton(), this.modeButton(), this.levelButton(),
          h("div", { class: "push" }),
          h("button", { class: "quiet square", id: "improve", title: t("Improve the prompt"), "aria-label": t("Improve the prompt"), disabled: this.improving,
            onclick: () => this.improve() }, this.improving ? h("span", { class: "spin" }) : icon("wand")),
          run && h("button", { class: "quiet square", title: run.paused ? t("Go on") : t("Pause"), "aria-label": run.paused ? t("Go on") : t("Pause the agents"), onclick: () => this.app.attempt(() => post("/api/run/pause", { paused: !run.paused })) }, icon(run.paused ? "play" : "pause")),
          this.later = run && h("button", { class: "quiet square", title: t("Put in line"), "aria-label": t("Put in line"), onclick: () => this.send() }, icon("send")),
          run ? h("button", { class: "go", title: t("Stop"), "aria-label": t("Stop the agents"), onclick: () => this.app.attempt(() => post("/api/run/stop")) }, icon("stop"))
            : h("button", { class: "go", title: t("Send"), "aria-label": t("Send"), onclick: () => this.send() }, icon("send")))),
      this.under = h("div", { class: "under" }),
    ].filter(Boolean));
    this.drawUnder();
    this.drawMore();
    this.moveSitters();
    this.grow();
    if (at) { write.focus(); write.setSelectionRange(...at); }
  }

  whoButton() {
    const names = { team: t("Team"), both: t("Both"), duel: t("Duel") };
    const { accounts, preferences } = this.app.state;
    const two = rivals(this.app.state).length > 1;
    const open = (e) => {
      const line = (id, about) => h("button", { "aria-current": this.to === id && "true", onclick: () => this.choose(id) },
        h("i", { class: `dot ${tint(id)}` }), h("span", {}, names[id] ?? nameOf(id), about && h("small", {}, about)));
      const missing = Object.keys(VENDORS).filter((a) => !accounts[a].ready);
      const others = accounts.providers.filter((p) => p.ready);
      toggleMenu(e.currentTarget, [
        line("infinity", t("Goes on with the next service when one runs out.")), h("hr"),
        line("team", teamInWords(preferences.team)), line("both", t("Claude answers first, then ChatGPT.")),
        two ? line("duel", t("Each does the same alone. You take the best one."))
          : h("button", { onclick: () => this.app.openAccounts() }, h("i", { class: "dot off" }), h("span", {}, t("Duel"), h("small", {}, t("Connect a second AI for it.")))), h("hr"),
        Object.keys(VENDORS).filter((a) => accounts[a].ready).map((a) => line(a)), others.map((p) => line(p.id)),
        missing.map((a) => h("button", { onclick: () => this.app.openAccounts() }, h("i", { class: "dot off" }), h("span", {}, nameOf(a)), h("span", { class: "last" }, t("Connect")))),
        h("hr"), h("button", { onclick: () => this.app.openAccounts("team") }, icon("team"), h("span", {}, t("Change the team"))),
        h("button", { onclick: () => this.app.openAccounts("providers") }, icon("plus"), h("span", {}, t("Connect another provider"))),
      ].flat(2), { up: this.app.area !== "home" || this.app.chat.messages.length > 0 });
    };
    return h("div", { class: "menu-holder" }, h("button", { class: "pick", id: "who", "aria-label": t("Who answers: {name}", { name: names[this.to] ?? nameOf(this.to) }), "aria-haspopup": "true", "aria-expanded": "false", onclick: open },
      h("i", { class: `dot ${tint(this.to)}` }), h("b", {}, names[this.to] ?? nameOf(this.to)), icon("down")));
  }

  modelButton() {
    if (this.to === "team" || this.to === "both") return null;
    if (this.to === "duel") return this.rivalsButton();
    if (this.to === "infinity") {
      const now = answersNow(this.app.state.infinity);
      return h("button", { class: "pick yields", title: t("Who comes after whom"), onclick: () => this.app.go("infinity") }, h("span", {}, now ? t("{name} answers", { name: nameOf(now) }) : t("Nobody is ready")), icon("right"));
    }
    const { accounts, preferences } = this.app.state;
    if (!isReady(accounts, this.to)) return h("button", { class: "pick yields", onclick: () => this.app.openAccounts() }, h("span", {}, t("Connect {name}", { name: nameOf(this.to) })));
    const now = this.modelOf(this.to);
    return h("div", { class: "menu-holder yields" }, h("button", { class: "pick", "aria-label": t("Model"), "aria-haspopup": "true", "aria-expanded": "false", onclick: async (e) => {
      const button = e.currentTarget;
      const listed = await this.app.attempt(() => this.list(this.to));
      if (!listed || !button.isConnected) return;
      const vendor = this.to in VENDORS;
      const pick = (id) => () => this.app.prefer(vendor ? { [this.to]: { ...preferences[this.to], model: id } }
        : { providers: { ...preferences.providers, [this.to]: { ...preferences.providers[this.to], model: id } } });
      const lines = (words) => [vendor && !words && h("button", { "aria-current": !now && "true", onclick: pick(null) }, h("span", {}, t("The account’s default"))),
        listed.filter((m) => `${m.name} ${m.id}`.toLowerCase().includes(words)).slice(0, 120).map((m) => h("button", { "aria-current": m.id === now && "true", title: m.id, onclick: pick(m.id) }, h("span", {}, m.name)))];
      toggleMenu(button, lines("").flat(), { find: listed.length > 10 && lines, hint: t("Search the models"), up: this.app.area !== "home" || this.app.chat.messages.length > 0 });
    } }, h("span", {}, now ? this.nameOfModel(now) : t("Default model")), icon("down")));
  }

  rivalsButton() {
    const now = rivals(this.app.state);
    const names = (agents) => agents.map(nameOf).join(" × ");
    const words = h("span", {}, names(now));
    const open = (e) => {
      const boxes = readyOnes(this.app.state.accounts).map((a) => h("label", {}, h("input", { type: "checkbox", value: a, checked: now.includes(a), onchange: () => follow(true) }), h("i", { class: `dot ${tint(a)}` }), h("span", {}, nameOf(a))));
      const follow = (changed) => {
        const all = boxes.map((b) => b.firstChild);
        const chosen = all.filter((b) => b.checked).map((b) => b.value);
        for (const box of all) box.disabled = box.checked ? chosen.length < 3 : chosen.length >= MOST_RIVALS;
        if (!changed) return;
        words.textContent = names(chosen);
        this.duelBetween(chosen);
      };
      follow(false);
      toggleMenu(e.currentTarget, h("fieldset", { class: "rivals" }, h("legend", {}, t("Who fights the duel? Two to four.")), boxes), { up: this.app.area !== "home" || this.app.chat.messages.length > 0 });
    };
    return h("div", { class: "menu-holder yields" }, h("button", { class: "pick", id: "rivals", "aria-label": t("Rivals: {names}", { names: names(now) }), "aria-haspopup": "true", "aria-expanded": "false", onclick: open }, words, icon("down")));
  }

  modeButton() {
    if (this.to === "duel") return null; // it has its own way of working
    const { run, preferences } = this.app.state;
    const now = MODES[this.mode];
    const open = (e) => toggleMenu(e.currentTarget, [
      Object.entries(MODES).map(([id, mode]) => h("button", { "aria-current": this.mode === id && "true", onclick: () => { this.mode = id; this.draw(); byId("write").focus(); } },
        icon(mode.icon), h("span", {}, t(mode.name), h("small", {}, t(mode.about))))),
      h("hr"), h("fieldset", { class: "parallel" }, h("legend", {}, t("Agents at the same time in Ultra Code")), [1, 2, 3, 4].map((n) => h("label", {},
        h("input", { type: "radio", name: "parallel", value: n, checked: preferences.ultra.parallel === n, onchange: () => this.app.prefer({ ultra: { parallel: n } }) }), h("span", {}, String(n))))),
    ].flat(), { up: this.app.area !== "home" || this.app.chat.messages.length > 0 });
    return h("div", { class: "menu-holder" }, h("button", { class: `pick${this.mode === "talk" ? "" : " on"}`, id: "mode", title: t(now.about), "aria-label": t("How they work: {mode}", { mode: t(now.name) }), "aria-haspopup": "true", "aria-expanded": "false", onclick: open },
      icon(now.icon), h("span", { class: "long" }, t(now.name)), icon("down")));
  }

  levelButton() {
    const { level } = this.app.state.preferences;
    this.level = h("button", { class: "pick", id: "level", title: t("Reasoning"), "aria-label": t("Reasoning: {level}", { level: levelName(level) }), "aria-haspopup": "true", "aria-expanded": "false",
      onclick: (e) => toggleMenu(e.currentTarget, new Meter(this.app, this.to).el, { up: true, wide: true }) }, brainPicture(level), h("span", { class: "long" }, levelName(level)));
    return h("div", { class: "menu-holder" }, this.level);
  }

  drawLevel() {
    const { level } = this.app.state.preferences;
    this.level.setAttribute("aria-label", t("Reasoning: {level}", { level: levelName(level) }));
    fill(this.level, brainPicture(level), h("span", { class: "long" }, levelName(level)));
  }

  modelOf(agent) {
    const { preferences } = this.app.state;
    return agent in VENDORS ? preferences[agent].model : preferences.providers[agent]?.model;
  }

  nameOfModel(id) {
    return Object.values(this.models).flat().find((m) => m.id === id)?.name ?? id.split("/").at(-1);
  }

  async list(agent) {
    const { accounts } = this.app.state;
    const about = accounts[agent];
    const at = `${agent} ${about?.via ?? ""} ${about?.account?.email ?? ""}`;
    this.models[at] ??= (await get(`/api/accounts/${agent}/models`)).models;
    return this.models[at];
  }

  drawUnder() {
    if (!this.under) return;
    const { accounts, preferences, stage, folders } = this.app.state;
    const plan = members(this.to, this.app.state).includes("chatgpt") && accounts.chatgpt.via === "account" && accounts.chatgpt.ready;
    const alone = this.app.area === "home";
    const place = folders.code?.path ?? folders.vault?.path;
    fill(this.under, ...[
      this.to === "team" && this.mode === "talk" ? h("span", {}, teamInWords(preferences.team)) : alone
        ? h("span", {}, stage.project ? stage.project.name : t("No project is open yet"))
        : this.to === "duel" ? h("span", {}, t("Each does the same alone. You take the best one.")) : this.to === "both" ? h("span", {}, t("Claude answers first, then ChatGPT.")) : h("span"),
      plan ? h("span", {}, t("Using ChatGPT plan"), " ", h("a", { href: "https://chatgpt.com/settings/usage", target: "_blank", rel: "noreferrer noopener" }, t("Manage usage")))
        : alone && place && h("span", {}, place),
    ].filter(Boolean));
  }

  drawMore() {
    const { providers } = this.app.state.accounts;
    fill(byId("more"), this.app.area === "home" ? h("button", { class: "quiet", onclick: () => this.app.openAccounts(this.app.none ? "accounts" : "providers") },
      t("Connect Claude, ChatGPT and {n} other providers, free ones included", { n: providers.length }), icon("right")) : "");
  }

  /** The two embers on the box. They sleep in still mode. */
  moveSitters() {
    if (!this.sitters.length || document.hidden) return;
    this.beat = (this.beat ?? 0) + 1;
    const quiet = still();
    for (const { side, canvas } of this.sitters) {
      const ctx = canvas.getContext("2d");
      ctx.setTransform(3, 0, 0, 3, 0, 0);
      ctx.clearRect(0, 0, 22, 20);
      const n = quiet ? 0 : this.beat;
      const left = side === "left";
      const walk = this.walks[side];
      const ahead = quiet ? 0 : this.stroll(walk, left);
      canvas.style.transform = `translateX(${quiet ? 0 : walk.x}px)`;
      const step = ahead ? 1 + (n % 2) : 0;
      const mood = this.cheer || (!left && n % 40 > 34) ? "happy" : n % (left ? 17 : 13) === 4 ? "blink" : "idle";
      const y = this.cheer && !quiet && (n + left) % 2 ? 1 : 3; // they hop while the user writes
      if (left) ember(ctx, 0, y, "claude", { flame: n, mood, step, flip: ahead < 0, tool: ahead ? null : n % 24 > 18 && n % 2 ? "down" : "up" });
      else ember(ctx, 3, y, "chatgpt", { flame: n + 1, mood, step, flip: ahead <= 0 });
    }
    if (this.cheer) this.cheer--;
  }

  /** One step of a small walk along the edge of the box. Returns the direction, 0 at rest. */
  stroll(walk, left) {
    if (walk.x === walk.to) {
      if (walk.rest-- > 0) return 0;
      walk.rest = 16 + Math.floor(Math.random() * 40);
      walk.to = (left ? 1 : -1) * STEP * Math.floor(Math.random() * 28);
    }
    const ahead = Math.sign(walk.to - walk.x);
    walk.x += ahead * STEP;
    return ahead;
  }

  // --- writing ---

  typed() {
    this.grow();
    this.cheer = 5;
    const box = byId("write");
    if (/(^|\s)@$/.test(box.value.slice(0, box.selectionStart))) this.mentions(this.plus);
  }

  grow() {
    const box = byId("write");
    if (!box) return;
    if (this.later) this.later.hidden = !(box.value.trim() || this.files.list.some((one) => !one.going)); // nothing to put in line
    box.style.height = "26px";
    box.style.height = `${Math.min(Math.max(box.scrollHeight - 14, 26), this.app.area === "home" ? MOST.home : MOST.side)}px`;
  }

  /** `files` offers to attach some too; a typed @ only mentions. */
  async mentions(button, files) {
    const { stage, folders, preferences } = this.app.state;
    const names = async (which) => (folders[which] && preferences[which].agents
      ? (await get(`/api/folders/${which}/tree`)).entries.filter((e) => !e.folder).map((e) => e.path) : []);
    const [notes, code, skills] = await Promise.all([names("vault").catch(() => []), names("code").catch(() => []),
      get("/api/skills").then((found) => found.skills.filter((s) => s.on)).catch(() => [])]);
    const all = [
      ...stage.objects.map((o) => ["cube", o.name, `“${o.name}”`]),
      ...notes.filter((n) => n.endsWith(".md")).map((n) => ["vault", n.slice(0, -3), `[[${n.slice(0, -3)}]]`]),
      ...code.map((f) => ["code", f, `\`${f}\``]),
      ...skills.map((s) => ["skill", s.name, t("Use the skill {name}.", { name: s.name })]),
    ];
    const lines = (words) => {
      const found = all.filter(([, name]) => name.toLowerCase().includes(words)).slice(0, 60)
        .map(([kind, name, text]) => h("button", { title: name, onclick: () => setTimeout(() => this.insert(text)) }, icon(kind), h("span", {}, name)));
      if (files && !words) {
        found.unshift(h("button", { onclick: () => this.files.choose(false) }, icon("file"), h("span", {}, t("Attach files"), h("small", {}, t("Pictures, videos, sounds, texts, 3D and Roblox files")))),
          h("button", { onclick: () => this.files.choose(true) }, icon("folder"), h("span", {}, t("Attach a folder"))), all.length > 0 && h("hr"));
      }
      return found.length ? found : [h("p", {}, all.length ? t("Nothing has this name.") : t("Objects, notes, files and skills appear here once there are some."))];
    };
    toggleMenu(button, lines(""), { find: lines, hint: t("Object, note, file or skill"), up: this.app.area !== "home" || this.app.chat.messages.length > 0 });
  }

  send() {
    const { app } = this;
    const text = this.text.trim();
    const files = this.files.take();
    if (!text && !files.length) return;
    const [here, to, answers] = [app.chat.id, this.to, app.chat.goal.asks];
    const mode = to === "duel" ? "talk" : this.mode;
    byId("write").value = ""; // while files are on their way, the next message can be written
    this.grow();
    const go = app.state.run ? this.later : this.root.querySelector(".go"); // it waits in line, or it goes
    move(go, { transform: "scale(.72)" }, { ms: 300, ease: BLOW });
    sparks(go, { many: 16 });
    this.way = this.way.then(() => app.attempt(async () => {
      try {
        const id = here ?? app.chat.id ?? (await post("/api/conversations")).id;
        if (!app.chat.id) await app.open(id);
        const names = await this.files.send(id, files);
        let chat = false;
        if (answers) await post(`/api/conversations/${id}/goal/go-on`, { answer: text, files: names });
        else chat = (await post(`/api/conversations/${id}/messages`, { text, to, mode, files: names })).small_talk;
        this.files.sent(files);
        // Both are for one wish: what comes next is a remark about it. A greeting is no wish.
        if (!chat && mode === this.mode && ["goal", "ask"].includes(mode)) this.mode = "talk";
        fill(this.improved);
        if (app.chat.id === id) app.chat.box.scrollTop = app.chat.box.scrollHeight;
      } catch (problem) {
        this.files.keep(files);
        this.write([text, this.text].filter(Boolean).join("\n")); // nothing that was written gets lost
        throw problem;
      }
    }));
  }

  continueWith(agent) {
    this.choose(agent);
    this.write(t("Go on from here."));
  }

  // --- the improver ---

  async improve() {
    const before = this.text.trim();
    if (!before) return byId("write").focus();
    const { accounts, preferences, infinity } = this.app.state;
    const agent = [this.to === "infinity" ? answersNow(infinity) : this.to === "team" ? preferences.team.planner ?? preferences.team.builder : this.to === "duel" ? rivals(this.app.state)[0] : this.to, ...readyOnes(accounts)].find((a) => a && isReady(accounts, a));
    if (!agent) return this.app.openAccounts();
    this.improving = true;
    this.draw();
    const found = await this.app.attempt(() => post("/api/improve", { text: before, agent }));
    this.improving = false;
    this.draw();
    if (!found) return undefined;
    const better = new Better(this.app, before, agent, found, (text) => {
      fill(this.improved);
      this.write(text ?? this.text);
    });
    fill(this.improved, better.el);
    return undefined;
  }
}
