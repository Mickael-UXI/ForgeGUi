// Puts the parts together: state from the server, its events, the stage, and the composer.

import { Accounts, teamInWords } from "./accounts.js";
import { Problem, call, get, post, tool } from "./api.js";
import { AGENTS, Chat } from "./chat.js";
import { byId, closeMenu, dialog, h, icon, toast, toggleMenu } from "./dom.js";
import { language, setLanguage, t } from "./i18n.js";
import { StageView, WAYS } from "./stage.js";

const FORMATS = [["glb", "GLB", "Unity, Godot, Unreal, web"], ["fbx", "FBX", "Unity, Unreal, Roblox"], ["obj", "OBJ", "Any 3D program"],
  ["stl", "STL", "3D printing"], ["blend", "Blender", "Blender"]];
const IDEAS = [
  "Make a wooden stool, 45 cm tall, with three legs",
  "Make a low-poly sword for a game, with a leather grip",
  "Look at the scene and tell me what could be better",
];

class App {
  async start() {
    this.state = await get("/api/state");
    setLanguage(this.state.preferences.language);
    this.accounts = new Accounts(this);
    this.chat = new Chat(this);
    byId("app").hidden = false;
    this.drawTalkTop();
    this.drawComposer();
    this.startStage();
    this.listen(this.state.seq);
    const last = this.state.run?.conversation ?? this.state.conversations[0]?.id ?? null;
    await this.attempt(() => this.chat.open(last));
    this.drawTalkTop();
  }

  /** Do something that can fail, and say so when it does. */
  async attempt(work) {
    try {
      return await work();
    } catch (error) {
      if (!(error instanceof Problem)) console.error(error);
      const connect = error.action === "connect" && !document.querySelector("dialog[open]");
      toast(error instanceof Problem ? t(error.message) : t("Something went wrong in this window."), {
        hint: error.hint && t(error.hint), bad: true,
        action: connect && h("button", { class: "button", onclick: () => this.openAccounts() }, t("Open accounts")),
      });
      return undefined;
    }
  }

  // --- events ---

  listen(seq) {
    const events = new EventSource(`/api/events?after=${seq}`);
    events.onmessage = ({ data, lastEventId }) => {
      const event = { ...JSON.parse(data), seq: Number(lastEventId) };
      if (event.kind === "reset") return location.reload();
      this.take(event);
    };
    let gone = 0;
    events.onerror = () => {
      clearTimeout(gone);
      gone = setTimeout(() => events.readyState !== EventSource.OPEN
        && toast(t("Forge Studio is not running."), { hint: t("Open it again."), bad: true }), 4000);
    };
    events.onopen = () => clearTimeout(gone);
  }

  take(event) {
    const { state } = this;
    if (event.kind === "stage") {
      const { kind: _k, seq: _s, ...stage } = event;
      state.stage = stage;
      this.drawStage();
    } else if (event.kind === "accounts") {
      state.accounts = event.accounts;
      this.accountsChanged();
    } else if (event.kind === "preferences") {
      state.preferences = event.preferences;
      this.accountsChanged();
    } else if (event.kind === "sign_in") this.accounts.signedIn(event);
    else if (event.kind === "run") {
      state.run = event.run;
      this.drawComposer();
    } else if (event.kind === "conversation") {
      const { id, title, updated_at } = event;
      state.conversations = [{ id, title, updated_at }, ...state.conversations.filter((c) => c.id !== id)];
      this.drawTalkTop();
    } else if (event.kind === "conversation_deleted") {
      state.conversations = state.conversations.filter((c) => c.id !== event.id);
      if (this.chat.id === event.id) this.attempt(() => this.chat.open(null));
      this.drawTalkTop();
    } else this.chat.take(event);
  }

  accountsChanged() {
    this.accounts.draw();
    this.drawTalkTop();
    this.drawComposer();
    if (!this.chat.messages.length && !this.chat.waiting) this.chat.render();
  }

  openAccounts() {
    this.accounts.open();
  }

  // --- the stage ---

  startStage() {
    try {
      this.view = new StageView(byId("view"), { pick: (name) => this.pick(name), move: () => this.moveChip() });
    } catch (error) {
      console.error(error);
    }
    byId("view").setAttribute("aria-label", t("3D view of the scene"));
    byId("view-tools").append(...this.viewTools());
    byId("stage-actions").append(
      this.undo = h("button", { class: "button", title: t("Undo the last change"), onclick: () => this.attempt(async () => {
        await tool("forge_undo");
        toast(t("The last change is undone"));
      }) }, icon("undo"), h("span", { class: "words" }, t("Undo"))),
      h("div", { class: "menu-holder" }, this.exporter = h("button", { class: "button main", "aria-haspopup": "true", "aria-expanded": "false",
        onclick: (e) => toggleMenu(e.currentTarget, FORMATS.map(([id, name, use]) =>
          h("button", { onclick: () => this.export(id) }, h("b", {}, name), h("span", { class: "dim" }, t(use)))), { right: true }) },
      t("Export"), icon("down"))));
    this.drawStage();
  }

  viewTools() {
    const go = (way) => () => this.view?.frame(null, WAYS[way]);
    const flip = (name, label, change) => h("button", { class: "quiet", title: label, "aria-label": label, "aria-pressed": "false",
      onclick: (e) => {
        const on = e.currentTarget.getAttribute("aria-pressed") !== "true";
        e.currentTarget.setAttribute("aria-pressed", String(on));
        change(on);
      } }, icon(name));
    const all = t("Show everything");
    return [
      h("button", { class: "quiet", title: all, "aria-label": all, onclick: go("corner") }, icon("frame")),
      h("button", { class: "quiet", onclick: go("front") }, t("Front")),
      h("button", { class: "quiet", onclick: go("side") }, t("Side")),
      h("button", { class: "quiet", onclick: go("top") }, t("Top")),
      flip("wire", t("Edges"), (on) => this.view?.setWire(on)),
      flip("turn", t("Turn slowly"), (on) => this.view?.turn(on)),
    ];
  }

  drawStage() {
    const { stage } = this.state;
    this.drawProject();
    this.drawObjects();
    this.drawNote();
    const has = stage.objects.length > 0;
    this.undo.hidden = !stage.project;
    this.exporter.hidden = !has;
    byId("view-tools").hidden = !stage.has_model;
    if (stage.blender === "ready" && this.view) this.attempt(() => this.view.show(stage));
  }

  drawProject() {
    const { project, unsaved, objects, totals, blender } = this.state.stage;
    if (!project) return byId("project").replaceChildren(
      h("button", { class: "project-name", "aria-haspopup": "true", "aria-expanded": "false", onclick: (e) => this.projectMenu(e.currentTarget) },
        h("span", {}, "Forge Studio"), icon("down")));
    const count = t(objects.length === 1 ? "1 object" : "{n} objects", { n: objects.length });
    const faces = totals.tris ? t("{n} triangles", { n: totals.tris.toLocaleString(language) }) : "";
    return byId("project").replaceChildren(
      h("button", { class: "project-name", "aria-haspopup": "true", "aria-expanded": "false", onclick: (e) => this.projectMenu(e.currentTarget) },
        h("span", {}, project.name), icon("down")),
      h("p", { class: "project-state" }, blender === "ready"
        ? [count, faces && `, ${faces}`, unsaved && `. ${t("Not saved yet")}`] : t("Blender stopped")));
  }

  async projectMenu(button) {
    const listed = this.state.stage.blender === "ready" ? (await this.attempt(() => tool("forge_list_projects")))?.data.projects ?? [] : [];
    const { project } = this.state.stage;
    toggleMenu(button, [
      project && h("button", { onclick: () => this.save() }, t("Save")),
      h("button", { onclick: () => this.newProject() }, t("New project")),
      listed.length > 0 && h("hr"),
      listed.map((p) => h("button", { "aria-current": p.slug === project?.slug && "true", onclick: () => this.leave(() => tool("forge_open_project", { project: p.slug })) },
        h("span", {}, p.name))),
    ].flat().filter(Boolean));
  }

  save() {
    return this.attempt(async () => {
      await tool("forge_save_project");
      toast(t("Saved"));
    });
  }

  /** Go to another project, but not over unsaved work. */
  leave(go) {
    if (this.state.run) return toast(t("The agents are still working."), { hint: t("Wait, or stop them first."), bad: true });
    if (!this.state.stage.unsaved || !this.state.stage.project) return this.attempt(go);
    const box = dialog(t("Save “{name}” first?", { name: this.state.stage.project.name }), h("div", { class: "dialog-body" },
      h("p", {}, t("It has changes that are not saved.")),
      h("div", { class: "row end" },
        h("button", { class: "button", onclick: () => { box.close(); this.attempt(go); } }, t("Go on without saving")),
        h("button", { class: "button main", onclick: () => { box.close(); this.attempt(async () => { await tool("forge_save_project"); await go(); }); } }, t("Save and go on")))),
    { size: "small", close: t("Close") });
    return undefined;
  }

  newProject() {
    const name = h("input", { type: "text", maxlength: "60", required: true });
    const box = dialog(t("New project"), h("div", { class: "dialog-body" },
      h("form", { onsubmit: (e) => {
        e.preventDefault();
        box.close();
        this.leave(() => tool("forge_create_project", { name: name.value.trim() }));
      } }, h("label", { class: "field" }, h("span", {}, t("Name")), name),
      h("div", { class: "row end" }, h("button", { class: "button main" }, t("Create project"))))), { size: "small", close: t("Close") });
    name.focus();
  }

  export(format) {
    return this.attempt(async () => {
      const close = toast(t("Exporting…"));
      const name = this.state.stage.project?.name.slice(0, 60);
      const result = await tool("forge_export_asset", { format, name }).finally(close);
      const path = result.artifacts?.[0]?.path;
      toast(t("Exported as {format}", { format: format.toUpperCase() }), { hint: path, action: path && h("button", { class: "button", onclick: () => this.attempt(() => post("/api/reveal", { path })) }, t("Show file")) });
    });
  }

  drawObjects() {
    const { objects } = this.state.stage;
    byId("objects").setAttribute("aria-label", t("Objects"));
    byId("objects").replaceChildren(...objects.map((o) => h("button", { "aria-pressed": String(o.name === this.view?.selected), title: o.name,
      onclick: () => { this.pick(o.name); this.view?.frame(o.name); } }, h("span", {}, o.name), h("span", { class: "size" }, measure(o.dimensions_m)))));
  }

  pick(name) {
    this.view?.select(name);
    this.drawObjects();
    const object = this.state.stage.objects.find((o) => o.name === name);
    if (object) byId("chip").replaceChildren(h("b", {}, name), h("span", { class: "size" }, measure(object.dimensions_m)),
      h("button", { class: "quiet", onclick: () => this.mention(name) }, t("Mention")));
    this.moveChip();
  }

  moveChip() {
    const at = this.view?.anchor();
    const chip = byId("chip");
    chip.hidden = !at;
    if (!at) return;
    const room = byId("stage").clientWidth;
    const x = Math.max(8, Math.min(at[0] - chip.offsetWidth / 2, room - chip.offsetWidth - 8));
    chip.style.transform = `translate(${x}px, ${Math.max(72, at[1] - chip.offsetHeight - 14)}px)`;
  }

  drawNote() {
    const { blender, problem, has_model: hasModel } = this.state.stage;
    const note = byId("stage-note");
    let content = null;
    if (blender === "missing" || (blender === "failed" && problem.code !== "BLENDER_NOT_FOUND")) {
      const path = h("input", { type: "text", "aria-label": t("Where Blender is"), placeholder: "C:\\Program Files\\Blender Foundation\\Blender 5.0\\blender.exe" });
      content = [
        h("h2", {}, blender === "missing" ? t("Blender is needed") : t("Blender did not start")),
        h("p", {}, blender === "missing" ? t("Forge Studio builds everything in Blender, which is free. Install it, then come back.") : t(problem.message)),
        h("p", {}, h("a", { href: "https://www.blender.org/download/", target: "_blank", rel: "noreferrer noopener" }, t("Download Blender"))),
        h("form", { onsubmit: (e) => { e.preventDefault(); this.attempt(() => post("/api/blender", { path: path.value.trim() || null })); } },
          path, h("button", { class: "button main" }, t("Look again"))),
      ];
    } else if (blender === "starting") content = [h("p", {}, t("Starting Blender…"))];
    else if (problem) content = [h("h2", {}, t(problem.message)), h("p", {}, t(problem.hint ?? ""))];
    note.hidden = !content || hasModel;
    if (content) note.replaceChildren(...content);
  }

  // --- the conversation's top ---

  drawTalkTop() {
    const { conversations, accounts } = this.state;
    const current = conversations.find((c) => c.id === this.chat.id);
    const label = t("Accounts");
    byId("talk-top").replaceChildren(
      h("div", { class: "menu-holder" }, h("button", { class: "quiet title", "aria-haspopup": "true", "aria-expanded": "false",
        onclick: (e) => this.conversationMenu(e.currentTarget) }, h("span", {}, current?.title || t("New conversation")), icon("down"))),
      h("div", {},
        h("button", { class: "quiet", onclick: () => this.openAccounts() }, label,
          h("span", { class: "dots" }, Object.keys(AGENTS).map((a) => h("span", { class: `dot ${a} ${accounts[a].ready ? "on" : ""}`,
            title: `${AGENTS[a]}: ${accounts[a].ready ? t("connected") : t("not connected")}` })))),
        h("button", { class: "quiet square", title: t("New conversation"), "aria-label": t("New conversation"), onclick: () => this.newConversation() }, icon("plus"))));
  }

  conversationMenu(button) {
    const { conversations } = this.state;
    toggleMenu(button, conversations.length ? conversations.map((c) => h("div", { class: "line" },
      h("button", { "aria-current": c.id === this.chat.id && "true", onclick: () => this.attempt(async () => { await this.chat.open(c.id); this.drawTalkTop(); }) }, h("span", {}, c.title)),
      h("button", { class: "quiet square", title: t("Rename"), "aria-label": t("Rename “{name}”", { name: c.title }), onclick: () => this.rename(c) }, icon("pen")),
      h("button", { class: "quiet square", title: t("Delete"), "aria-label": t("Delete “{name}”", { name: c.title }), onclick: () => this.remove(c) }, icon("trash"))))
      : [h("p", {}, t("Your conversations will be listed here."))]);
  }

  newConversation() {
    this.attempt(() => this.chat.open(null)).then(() => { this.drawTalkTop(); byId("write").focus(); });
  }

  rename(c) {
    const name = h("input", { type: "text", value: c.title, maxlength: "120" });
    const box = dialog(t("Rename the conversation"), h("div", { class: "dialog-body" }, h("form", { onsubmit: (e) => {
      e.preventDefault();
      box.close();
      this.attempt(() => call("PATCH", `/api/conversations/${c.id}`, { title: name.value }));
    } }, h("label", { class: "field" }, h("span", {}, t("Name")), name),
    h("div", { class: "row end" }, h("button", { class: "button main" }, t("Rename"))))), { size: "small", close: t("Close") });
    name.select();
  }

  remove(c) {
    const box = dialog(t("Delete “{name}”?", { name: c.title }), h("div", { class: "dialog-body" },
      h("p", {}, t("The messages and their pictures are deleted. Your 3D project stays as it is.")),
      h("div", { class: "row end" },
        h("button", { class: "button", onclick: () => box.close() }, t("Keep it")),
        h("button", { class: "button main", onclick: () => { box.close(); this.attempt(() => call("DELETE", `/api/conversations/${c.id}`)); } }, t("Delete")))),
    { size: "small", close: t("Close") });
  }

  welcome() {
    const { accounts } = this.state;
    const none = !accounts.claude.ready && !accounts.chatgpt.ready;
    return h("div", { class: "welcome" },
      h("h1", {}, t("What do you want to make?")),
      h("p", {}, none ? t("Connect Claude, ChatGPT or both. They build in the scene on the left while you watch.")
        : t("Describe it. You see every step in the scene and decide about risky ones.")),
      Object.keys(AGENTS).some((a) => !accounts[a].ready) && h("div", { class: "connect" }, Object.keys(AGENTS).map((a) =>
        !accounts[a].ready && h("button", { class: a, onclick: () => this.openAccounts() }, h("b", {}, AGENTS[a]), h("span", {}, t("Connect"))))),
      !none && h("ul", { class: "ideas" }, IDEAS.map((idea) => h("li", {}, h("button", { onclick: () => this.write(t(idea)) }, t(idea))))));
  }

  // --- the composer ---

  get to() {
    const { accounts } = this.state;
    return this.chosen ?? (accounts.claude.ready && accounts.chatgpt.ready ? "team" : accounts.chatgpt.ready ? "chatgpt" : "claude");
  }

  drawComposer() {
    const old = byId("write");
    const text = old?.value ?? "";
    const focused = document.activeElement === old && old;
    const at = focused ? [old.selectionStart, old.selectionEnd] : null;
    const { run, accounts, preferences } = this.state;
    const names = { ...AGENTS, both: t("Both"), team: t("Team") };
    const write = h("textarea", { id: "write", rows: "1", "aria-label": t("Message"), placeholder: t("Describe what to make or change"),
      oninput: (e) => grow(e.target),
      onkeydown: (e) => { if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); this.send(); } } });
    write.value = text;
    const who = { claude: ["claude"], chatgpt: ["chatgpt"], both: ["claude", "chatgpt"], team: Object.values(preferences.team) }[this.to];
    const plan = who.includes("chatgpt") && accounts.chatgpt.via === "account" && accounts.chatgpt.ready;
    byId("composer").replaceChildren(
      h("div", { class: "to", role: "radiogroup", "aria-label": t("Who answers") }, Object.entries(names).map(([id, name]) =>
        h("label", { class: id }, h("input", { type: "radio", name: "to", value: id, checked: this.to === id, onchange: () => {
          this.chosen = id;
          this.drawComposer();
          document.querySelector(`.to input[value=${id}]`).focus();
        } }), name))),
      h("div", { class: "write" }, write, run
        ? h("button", { class: "button main square", title: t("Stop"), "aria-label": t("Stop the agents"), onclick: () => this.attempt(() => post("/api/run/stop")) }, icon("stop"))
        : h("button", { class: "button main square", title: t("Send"), "aria-label": t("Send"), onclick: () => this.send() }, icon("send"))),
      h("div", { class: "under" },
        this.to === "team" ? h("span", {}, teamInWords(preferences.team), " ", h("button", { class: "link", onclick: () => this.accounts.team() }, t("Change the team")))
          : this.to === "both" ? h("span", {}, t("Claude answers first, then ChatGPT.")) : h("span"),
        plan && h("span", {}, t("Using ChatGPT plan"), " ", h("a", { href: "https://chatgpt.com/settings/usage", target: "_blank", rel: "noreferrer noopener" }, t("Manage usage")))));
    grow(write);
    if (at) { write.focus(); write.setSelectionRange(...at); }
  }

  write(text) {
    const box = byId("write");
    box.value = text;
    grow(box);
    box.focus();
  }

  mention(name) {
    const box = byId("write");
    const before = box.value && !/\s$/.test(box.value) ? " " : "";
    this.write(`${box.value}${before}“${name}” `);
  }

  continueWith(agent) {
    this.chosen = agent;
    this.drawComposer();
    this.write(t("Go on from here."));
  }

  send() {
    const box = byId("write");
    const text = box.value.trim();
    if (!text || this.state.run || this.sending) return;
    this.sending = true;
    this.attempt(async () => {
      const id = this.chat.id ?? (await post("/api/conversations")).id;
      if (!this.chat.id) await this.chat.open(id);
      await post(`/api/conversations/${id}/messages`, { text, to: this.to });
      if (box.isConnected) box.value = "";
      byId("write").value = "";
      grow(byId("write"));
      this.chat.box.scrollTop = this.chat.box.scrollHeight;
    }).finally(() => { this.sending = false; });
  }
}

function grow(box) {
  box.style.height = "24px";
  box.style.height = `${Math.min(box.scrollHeight, 200)}px`;
}

function measure(sizes) {
  if (!sizes) return "";
  const cm = Math.max(...sizes) < 1;
  const number = new Intl.NumberFormat(language, { maximumFractionDigits: cm ? 1 : 2 });
  return `${sizes.map((v) => number.format(cm ? v * 100 : v)).join(" × ")} ${cm ? "cm" : "m"}`;
}

document.addEventListener("keydown", (event) => {
  if ((event.ctrlKey || event.metaKey) && event.key === "s") {
    event.preventDefault();
    closeMenu();
    if (app.state?.stage.project) app.save();
  }
});

const app = new App();
app.start().catch((error) => {
  console.error(error);
  toast(error instanceof Problem ? error.message : "Forge Studio could not open.", { hint: error.hint, bad: true });
});
