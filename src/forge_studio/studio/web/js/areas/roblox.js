// From here into Roblox: the game that is open in Roblox Studio, the account, and what was uploaded.

import { call, post, tool } from "../api.js";
import { confirm, dialog, fill, h, icon, toast } from "../dom.js";
import { moment } from "../goods.js";
import { plain, t } from "../i18n.js";
import { addressOf } from "../library.js";

const SVG = "http://www.w3.org/2000/svg";
const PICTURES = ["picture", "sprite", "vfx", "ui"];
const SOUNDS = ["sound", "music"];
const LOOK_AGAIN_MS = 15000; // while Roblox is still checking something

export class Area {
  constructor(app, root) {
    this.app = app;
    this.files = [];
    root.className = "roblox";
    root.append(this.page = h("div", { class: "roblox-in" },
      h("header", {}, h("div", {}, h("h1", {}, "Roblox"), h("p", {}, t("What you make here goes straight into the game that is open in Roblox Studio.")))),
      this.bridge = h("section", { class: "cable", "aria-label": t("Connection with Roblox Studio") }),
      this.into = h("section", {}), this.account = h("section", {}), this.sent = h("section", {})));
  }

  get now() {
    return this.app.state.roblox;
  }

  get game() {
    return this.now.link.windows.find((w) => w.chosen);
  }

  async show() {
    this.shown = true;
    this.draw();
    await this.load();
    this.again();
  }

  hide() {
    this.shown = false;
    clearTimeout(this.timer);
  }

  take(event) {
    if (!this.shown) return;
    if (event.kind === "roblox") this.draw();
    else if (event.kind === "media" || (event.kind === "stage" && event.project?.slug !== this.slug)) this.load();
    else if (["stage", "folders"].includes(event.kind)) this.drawInto();
  }

  async load() {
    const { project } = this.app.state.stage;
    this.slug = project?.slug;
    this.files = project ? (await this.app.attempt(() => tool("forge_list_media")))?.data.files ?? [] : [];
    this.drawInto();
    this.drawSent();
  }

  /** Roblox sends no news, so what it still checks is asked for now and then. */
  again() {
    clearTimeout(this.timer);
    if (!this.shown || !this.now.uploads.some((u) => ["working", "reviewing"].includes(u.state))) return;
    this.timer = setTimeout(() => post("/api/roblox/refresh").catch(() => null).then(() => this.again()), LOOK_AGAIN_MS);
  }

  /** One thing at a time, with a sign on the button that was pressed. */
  async busy(button, work) {
    if (this.working) return undefined;
    this.working = true;
    const spin = h("i", { class: "spin" });
    button.prepend(spin);
    button.setAttribute("aria-busy", "true");
    try {
      return await this.app.attempt(work);
    } finally {
      this.working = false;
      spin.remove();
      button.removeAttribute("aria-busy");
      this.draw(); // what came in meanwhile
      this.again();
    }
  }

  /** All of it anew. Who was on a button or in a field stays there. */
  draw() {
    const held = document.activeElement;
    const part = [this.bridge, this.into, this.account, this.sent].find((p) => p.contains(held));
    const within = () => [...part.querySelectorAll("button, input, select, summary")];
    const at = part && within().indexOf(held);
    this.drawCable();
    this.drawInto();
    this.drawAccount();
    this.drawSent();
    if (part && document.activeElement !== held) within()[at]?.focus();
  }

  // --- the cable ---

  drawCable() {
    const { link } = this.now;
    const { game } = this;
    const install = (words, main = true) => h("button", { class: main ? "button main" : "button", onclick: (e) => this.busy(e.currentTarget, async () => {
      await post("/api/roblox/plugin");
      toast(t("The plugin is installed"), { hint: t("Close Roblox Studio and open it again, so that it finds the plugin.") });
    }) }, icon("download"), words);
    const say = game ? [t("Connected with “{name}”", { name: game.name || t("a game without a name") }), t("What you send lands there at once. Ctrl+Z in Roblox Studio takes it back.")]
      : !link.possible ? [t("There is no Roblox Studio on this system"), t("It exists for Windows and Mac. Uploads work here all the same.")]
        : link.plugin === "no" ? [t("Install the plugin first"), t("It is free, comes with Forge Studio and talks only to this computer.")]
          : [t("Waiting for Roblox Studio"), t("Open your game there. In the tab Plugins there is a button Forge Studio; if it asks, allow the plugin to reach 127.0.0.1.")];
    const old = game && !game.current;
    const many = link.windows.length > 1;
    fill(this.bridge,
      h("div", { class: game ? "ends on" : "ends" },
        h("div", { class: "program" }, icon("anvil"), h("b", {}, "Forge Studio")),
        cable(Boolean(game)),
        h("div", { class: "program" }, icon("blocks"), h("b", {}, "Roblox Studio"))),
      h("div", { class: "cable-say", role: "status" }, h("h2", {}, say[0]), h("p", {}, say[1]),
        old && h("p", { class: "bad" }, t("The plugin there is an older one. Close Roblox Studio and open it again.")),
        h("div", { class: "row" },
          many && h("label", { class: "field" }, h("span", {}, t("Send to")), h("select", { onchange: (e) => this.app.attempt(() => call("PUT", `/api/roblox/windows/${e.target.value}`)) },
            link.windows.map((w) => h("option", { value: w.id, selected: w.chosen }, w.name || t("a game without a name"))))),
          link.possible && link.plugin === "no" && install(t("Install the plugin")),
          link.plugin === "old" && install(t("Update the plugin")),
          link.plugin !== "no" && h("button", { class: "link", onclick: () => this.uninstall() }, t("Remove the plugin")))));
  }

  async uninstall() {
    const sure = await confirm(t("Remove the plugin?"), t("Roblox Studio is not connected any more. You can install it again at any time."), { go: t("Remove"), keep: t("Keep it"), close: t("Close") });
    if (sure) this.app.attempt(() => call("DELETE", "/api/roblox/plugin"));
  }

  // --- into the open game ---

  drawInto() {
    if (this.working) return;
    const { stage, folders } = this.app.state;
    const { game, now } = this;
    const screens = this.files.filter((f) => f.kind === "ui" && f.info.template !== undefined);
    const send = (words, body, can = true, main = false) => h("button", { class: main ? "button main" : "button", disabled: !game || !can,
      onclick: (e) => this.busy(e.currentTarget, async () => this.arrived(await post("/api/roblox/game", body))) }, words);
    const row = (picture, name, says, ...buttons) => h("li", {}, icon(picture), h("div", {}, h("b", {}, name), h("small", {}, says)), h("div", { class: "row" }, buttons));
    const count = stage.objects?.length ?? 0;
    fill(this.into, h("h2", {}, t("Into the open game")), h("ul", { class: "goes" },
      stage.maps.map((name) => row("map", name, t("A whole map as parts, with its light. It needs no account. A map of this name in the game makes room."),
        send(t("Put in"), { what: "map", name }, true, true))),
      row("cube", t("The 3D scene"), !count ? t("There is nothing in the scene yet.")
        : now.account.via ? t("{n} objects as one model. It is uploaded to your account first, then it stands in front of the camera.", { n: count })
          : t("Connect your Roblox account below: a model reaches the game through it."),
      send(t("Upload and put in"), { what: "scene", ...(this.group && { group: this.group }) }, count && now.account.via, true)),
      screens.map((f) => row("screen", f.name, t("A screen: its module goes to ReplicatedStorage, and a small script shows it."), send(t("Put in"), { what: "screen", name: f.name }))),
      row("code", folders.code ? t("The scripts of “{name}”", { name: folders.code.name }) : t("The scripts of your code folder"),
        folders.code ? t("Each goes where default.project.json says. Scripts that are the same stay untouched.") : t("Open a folder in the area Code first."), send(t("Put in"), { what: "folder" }, folders.code)),
      row("copy", t("The list of ids"), now.uploads.some((u) => u.asset) ? t("Everything you uploaded, as the module ForgeAssets for your scripts.") : t("It fills with what you upload below."),
        send(t("Put in"), { what: "ids" }, now.uploads.some((u) => u.asset)))),
    !game && h("p", { class: "dim" }, t("The buttons work as soon as a game is connected.")));
  }

  arrived({ paths = [], notes = [], changed, same, ...rest }) {
    const added = rest.new ?? paths.length;
    const words = changed === undefined ? t("It is in the game: {path}", { path: paths.join(", ") })
      : t("{a} new, {b} changed, {c} the same", { a: added, b: changed, c: same });
    toast(words, { hint: notes.map((n) => t(n)).join(" ") || undefined });
  }

  // --- the account ---

  drawAccount() {
    const { account } = this.now;
    const open = this.account.querySelector("details")?.open ?? !account.can_sign_in;
    const signIn = () => h("button", { class: "button main", onclick: (e) => this.busy(e.currentTarget, async () => {
      const { opened, address } = await post("/api/roblox/sign-in");
      if (!opened) toast(t("Open this address in your browser:"), { hint: address });
      else toast(t("Go on in your browser"));
    }) }, icon("out"), t("Sign in with Roblox"));
    const input = this.key ??= h("input", { type: "password", autocomplete: "off", spellcheck: "false", required: true }); // kept, with what is typed in it
    const form = h("form", { class: "inline-form key-form", onsubmit: (e) => {
      e.preventDefault();
      this.busy(e.submitter, async () => {
        await call("PUT", "/api/roblox/key", { key: input.value.trim() });
        input.value = "";
        toast(t("Roblox is connected"));
      });
    } }, h("label", { class: "field" }, h("span", {}, t("API key of your own")), input), h("button", { class: "button" }, t("Save the key")));
    const steps = h("ol", { class: "key-steps" },
      h("li", {}, t("Open Roblox’s page for keys and choose to create an API key.")),
      h("li", {}, t("Add the access “assets” with reading and writing, for yourself or your group.")),
      h("li", {}, t("Copy the key and paste it here. It stays in the password store of this computer.")));
    fill(this.account, h("h2", {}, t("Your Roblox account")),
      account.via ? h("div", { class: "account-now" }, icon("check"), h("div", {},
        h("b", {}, account.via === "account" ? account.name ?? t("Signed in") : t("With your own API key")),
        h("small", { class: account.problem ? "bad" : "" }, account.problem ? `${t(account.problem.message)} ${t(account.problem.hint)}` : account.ends ? t("Works until {when}", { when: moment(account.ends) }) : t("Uploads go to this account."))),
      account.groups.length > 0 && h("label", { class: "field" }, h("span", {}, t("Uploads belong to")), h("select", { onchange: (e) => { this.group = Number(e.target.value) || null; } },
        h("option", { value: "" }, t("You")), account.groups.map((g) => h("option", { value: g, selected: g === this.group }, t("Group {id}", { id: g }))))),
      h("button", { class: "button", onclick: (e) => this.busy(e.currentTarget, () => post("/api/roblox/check")) }, t("Check again")),
      account.via === "account" ? h("button", { class: "button", onclick: () => this.app.attempt(() => post("/api/roblox/sign-out")) }, t("Sign out"))
        : account.key !== "environment" && h("button", { class: "button", onclick: () => this.app.attempt(() => call("DELETE", "/api/roblox/key")) }, t("Remove the key")))
        : [h("p", { class: "dim" }, t("Models, pictures and sounds reach a game only through an account. Forge Studio never asks for your password.")),
          account.can_sign_in && h("div", { class: "row" }, signIn()),
          h("details", { open }, h("summary", {}, account.can_sign_in ? t("Or use an API key of your own") : t("Connect with an API key of your own")), steps,
            h("div", { class: "row" }, h("button", { class: "button", onclick: () => this.app.attempt(() => post("/api/roblox/open", { page: "keys" })) }, icon("out"), t("Open Roblox’s page for keys"))), form)]);
  }

  // --- what is at Roblox ---

  drawSent() {
    if (this.working) return;
    const { uploads, account } = this.now;
    const states = { working: [t("Roblox is working on it")], reviewing: [t("Being checked. It works for you meanwhile.")], approved: [t("Approved"), "good"], rejected: [t("Refused by Roblox’s moderation"), "bad"], lost: [t("The answer got lost. Look in the Creator Hub whether it is there."), "bad"] };
    const kinds = { Model: ["cube", t("Model")], Image: ["picture", t("Picture")], Audio: ["wave", t("Sound")] };
    fill(this.sent, h("div", { class: "sent-top" }, h("h2", {}, t("What you uploaded")), h("div", { class: "row" },
      uploads.length > 0 && h("button", { class: "button", onclick: () => this.app.attempt(() => post("/api/roblox/open", { page: "creations" })) }, icon("out"), t("Open the Creator Hub")),
      h("button", { class: "button", disabled: !account.via || !this.sendable.length, onclick: () => this.choose() }, icon("plus"), t("Upload files")))),
    uploads.length ? h("ul", { class: "sent" }, uploads.map((u) => {
      const [picture, kind] = kinds[u.kind];
      const [words, mood] = states[u.state];
      return h("li", {}, icon(picture), h("div", {}, h("b", {}, u.name), h("small", {}, `${kind}, ${moment(u.at)}`), h("small", { class: mood }, words)),
        u.uri && h("button", { class: "uri", title: t("Copy the id"), onclick: () => this.copy(u.uri) }, h("code", {}, u.uri), icon("copy")),
        u.kind !== "Image" && u.asset && u.state !== "rejected" && h("button", { class: "button", disabled: !this.game, onclick: (e) => this.busy(e.currentTarget, async () => this.arrived(await post("/api/roblox/game", { what: "upload", name: u.id }))) }, t("Put in")),
        h("button", { class: "quiet small-square", title: t("Take it off this list"), "aria-label": t("Take “{name}” off this list", { name: u.name }), onclick: () => this.forget(u) }, icon("close")));
    })) : h("p", { class: "dim" }, !this.app.state.stage.project ? t("Open a project to upload its pictures and sounds.") : t("Nothing yet. Each file is sent once and keeps its id, which works in all of your games.")));
  }

  get sendable() {
    return this.files.filter((f) => PICTURES.includes(f.kind) || SOUNDS.includes(f.kind));
  }

  async copy(text) {
    try {
      await navigator.clipboard.writeText(text);
      toast(t("Copied"), { hint: text });
    } catch { // a window without the clipboard permission
      toast(t("Copy it by hand"), { hint: text });
    }
  }

  async forget(upload) {
    const sure = await confirm(t("Take “{name}” off this list?", { name: upload.name }), t("Only this list forgets it. At Roblox it stays, and games that use it go on."), { go: t("Take it off"), keep: t("Keep it"), close: t("Close") });
    if (sure) this.app.attempt(() => call("DELETE", `/api/roblox/uploads/${upload.id}`));
  }

  /** Which files go up. It says before the click what cannot be taken back. */
  choose() {
    const chosen = new Set();
    const go = h("button", { class: "button main", disabled: true, onclick: async () => {
      const what = [...chosen];
      box.close();
      const top = this.sent.querySelector(".sent-top .button:last-child");
      const done = await this.busy(top, () => post("/api/roblox/uploads", { what, ...(this.group && { group: this.group }) }));
      if (done) toast(t("Sent to Roblox: {n}", { n: done.uploads.length }), { hint: done.notes.map((n) => t(n)).join(" ") || undefined, bad: done.notes.length > 0 });
    } }, t("Upload"));
    const pick = (f) => h("label", {}, h("input", { type: "checkbox", onchange: (e) => {
      chosen[e.target.checked ? "add" : "delete"](`${f.kind}/${f.name}`);
      go.disabled = !chosen.size || chosen.size > 20;
      go.textContent = chosen.size > 20 ? t("At most 20 at once") : chosen.size ? t("Upload {n}", { n: chosen.size }) : t("Upload");
    } }), SOUNDS.includes(f.kind) ? icon("wave") : h("img", { src: addressOf(f), alt: "", loading: "lazy" }), h("span", {}, f.name), h("small", {}, plain(f.kind)));
    const box = dialog(t("Upload files to Roblox"), h("div", { class: "dialog-body" },
      h("div", { class: "choose-files" }, this.sendable.map(pick)),
      h("p", { class: "dim" }, t("An upload stays in your Roblox account and Roblox checks it. Send only what is yours. Roblox allows few sounds a month.")),
      h("div", { class: "row end" }, h("button", { class: "button", onclick: () => box.close() }, t("Cancel")), go)), { close: t("Close") });
  }
}

/** Two halves of a cable with their plugs. They meet when the game is connected. */
function cable(on) {
  const svg = document.createElementNS(SVG, "svg");
  svg.setAttribute("class", on ? "wire on" : "wire");
  svg.setAttribute("viewBox", "135 0 130 80"); // the plugs; the cable goes on to both sides as far as there is room
  svg.setAttribute("aria-hidden", "true");
  const add = (name, attributes, into = svg) => {
    const el = document.createElementNS(SVG, name);
    for (const [key, value] of Object.entries(attributes)) el.setAttribute(key, value);
    into.append(el);
    return el;
  };
  for (const side of ["left", "right"]) {
    const half = add("g", { class: `half ${side}` });
    const left = side === "left";
    const d = left ? "M-400 40H0C60 40 70 58 120 58S160 40 176 40" : "M800 40H400C340 40 330 22 280 22S240 40 224 40";
    add("path", { d, class: "steel" }, half);
    add("path", { d, class: "bore" }, half);
    add("path", { d, class: "heat" }, half);
    add("rect", { x: left ? 172 : 200, y: 26, width: 28, height: 28, rx: 5, class: "plug" }, half);
    if (left) for (const y of [33, 43]) add("rect", { x: 200, y, width: 9, height: 4, rx: 1, class: "pin" }, half);
  }
  return svg;
}
