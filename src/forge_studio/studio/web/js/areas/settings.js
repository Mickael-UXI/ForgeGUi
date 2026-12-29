// Accounts, providers, the team, limits and the look of the app.

import { Accounts } from "../accounts.js";
import { nameOf, tint } from "../agents.js";
import { post } from "../api.js";
import { banner } from "../banners.js";
import { tokenBars } from "../charts.js";
import { fill, h, icon, outside, toast } from "../dom.js";
import { language, number, short, t } from "../i18n.js";
import { count, deal, move } from "../motion.js";
import { showReport } from "../report.js";
import { palette } from "../themes.js";

const WINDOWS = { requests: "Requests", tokens: "Tokens", "input-tokens": "Tokens to read", "output-tokens": "Tokens to write", plan: "The plan",
  five_hour: "Five hours", seven_day: "Seven days", seven_day_opus: "Seven days, Opus", seven_day_sonnet: "Seven days, Sonnet", overage: "Extra use" };
const KINDS = [["free", "Free to start"], ["local", "On this computer"], ["paid", "Paid by use"], ["own", "Your own server"]];

export class Area {
  constructor(app, root) {
    this.app = app;
    this.root = root;
    this.root.className = "settings";
    this.open = new Set(); // providers
    this.part = "accounts";
    this.accounts = new Accounts(app, () => this.draw());
    this.nav = h("nav", { "aria-label": t("Settings") });
    this.page = h("div", { class: "page", tabindex: "-1" });
    this.root.append(this.nav, this.page);
  }

  get parts() {
    return {
      accounts: ["key", t("Accounts"), () => this.drawAccounts()],
      providers: ["plus", t("More providers"), () => this.drawProviders()],
      team: ["team", t("Team"), () => this.drawTeam()],
      limits: ["wave", t("Limits and use"), () => this.drawLimits()],
      look: ["drop", t("Look and language"), () => this.drawLook()],
      help: ["help", t("Help and updates"), () => this.drawHelp()],
      safety: ["skill", t("Folders and privacy"), () => this.drawSafety()],
    };
  }

  show(part) {
    const order = Object.keys(this.parts);
    const way = part ? Math.sign(order.indexOf(part) - order.indexOf(this.part)) : 0;
    if (way) {
      this.part = part;
      this.page.scrollTop = 0;
    }
    this.draw();
    if (way) move(this.page, { opacity: 0, transform: `translateY(${way * 22}px)` }, { ms: 220 });
    for (const meter of this.page.querySelectorAll("meter")) count(meter.value, (n) => { meter.value = n; });
    deal(this.page.querySelectorAll(".themes label"), { each: 45 });
  }

  take(event) {
    if (["accounts", "preferences", "limits", "folders"].includes(event.kind) && this.app.area === "settings") this.draw();
  }

  signedIn(event) {
    this.accounts.signedIn(event);
  }

  /** Keeps what is half typed and where the focus is. */
  draw() {
    const typed = Object.fromEntries([...this.page.querySelectorAll("input[type=password], input[type=text], input[type=number]")].filter((i) => i.id && i.value !== i.defaultValue).map((i) => [i.id, i.value]));
    const focus = this.page.contains(document.activeElement) && document.activeElement.id;
    const scroll = this.page.scrollTop;
    const { parts } = this;
    fill(this.nav, this.head ??= banner("settings", t("Settings")), ...Object.entries(parts).map(([name, [picture, title]]) =>
      h("button", { "aria-current": name === this.part && "page", onclick: () => this.show(name) }, icon(picture), title)));
    fill(this.page, h("h2", {}, parts[this.part][1]), ...parts[this.part][2]().flat(2).filter(Boolean));
    for (const [id, value] of Object.entries(typed)) {
      const input = this.page.querySelector(`#${CSS.escape(id)}`);
      if (input) input.value = value;
    }
    if (focus) this.page.querySelector(`#${CSS.escape(focus)}`)?.focus();
    this.page.scrollTop = scroll;
  }

  // --- the pages ---

  drawAccounts() {
    const { accounts } = this.app.state;
    return [
      h("div", { class: "accounts" }, this.accounts.claude(accounts.claude), this.accounts.chatgpt(accounts.chatgpt)),
      h("label", { class: "switch" }, h("input", { type: "checkbox", id: "direct", checked: this.app.state.preferences.direct, onchange: (e) => this.app.prefer({ direct: e.target.checked }) }),
        h("span", {}, t("Go straight to the services"), h("small", {}, t("Ignores proxies and other addresses set on this computer, only inside Forge Studio. Leave it off when your network needs a proxy.")))),
      h("p", { class: "dim" }, t("Keys go into your system’s password store. Forge Studio sends your messages, the scene’s details and previews only to the account you choose here.")),
    ];
  }

  drawProviders() {
    const { providers } = this.app.state.accounts;
    return [
      h("p", { class: "dim" }, t("Each one answers messages and takes part in the team. Free plans have limits that change; their own pages say which apply today.")),
      KINDS.map(([kind, title]) => h("section", {}, h("h3", {}, t(title)), h("div", { class: "providers" },
        providers.filter((p) => p.kind === kind).map((p) => this.accounts.provider(p, this.open))))),
    ];
  }

  drawTeam() {
    return [h("p", { class: "dim" }, t("With “Team”, one model plans, one builds and one reviews. They can be of different companies.")), this.accounts.team()];
  }

  drawLimits() {
    const { usage, limits, preferences } = this.app.state;
    const today = Object.entries(usage.days[usage.today] ?? {});
    const windows = Object.entries(usage.windows).filter(([, found]) => found.length);
    const change = (part) => this.app.prefer({ limits: { ...this.app.state.preferences.limits, ...part } });
    const field = (name, title, usual) => {
      const input = h("input", { type: "number", id: `limit-${name}`, min: "1", value: String(preferences.limits[name] ?? ""), placeholder: usual ? String(usual) : t("No limit") });
      input.onchange = () => { if (input.checkValidity()) change({ [name]: input.value ? Number(input.value) : null }); else input.reportValidity(); };
      return h("label", { class: "field" }, h("span", {}, title), input);
    };
    return [
      h("h3", {}, t("What the providers say is left")),
      windows.length ? h("div", { class: "windows" }, windows.map(([agent, found]) => h("section", {}, h("h4", {}, h("i", { class: `dot ${tint(agent)}` }), nameOf(agent)), found.map((w) => this.window(w)))))
        : h("p", { class: "dim" }, t("Nothing yet. A provider tells its limits with its first answer, and some never do.")),
      h("h3", {}, t("Used today in Forge Studio")),
      today.length ? h("table", { class: "table" }, h("thead", {}, h("tr", {}, [t("Agent"), t("Turns"), t("Tokens read"), t("Tokens written")].map((x) => h("th", {}, x)))),
        h("tbody", {}, today.map(([agent, c]) => h("tr", {}, h("td", {}, nameOf(agent)), [c.turns, c.input_tokens, c.output_tokens].map((n) => h("td", {}, number(n)))))))
        : h("p", { class: "dim" }, t("Nothing was used today.")),
      h("p", { class: "dim" }, t("What a model reads again counts a tenth, as the providers bill it.")),
      tokenBars(usage.today, (day) => Object.values(usage.days[day] ?? {}).reduce((sum, c) => sum + c.input_tokens + c.output_tokens, 0)),
      h("h3", {}, t("Your own limits")),
      h("p", { class: "dim" }, t("A run stops when it reaches one of them.")),
      h("div", { class: "three" }, field("steps", t("Tool calls in one turn"), limits.max_steps), field("run_tokens", t("Tokens in one run"), limits.max_tokens), field("day_tokens", t("Tokens in one day"))),
    ];
  }

  window(w) {
    const used = w.used_part ?? (w.limit ? 1 - (w.left ?? 0) / w.limit : null);
    const until = w.resets_at && new Date(w.resets_at * 1000);
    const when = until && t("Starts again {when}", { when: until.toLocaleString(language, until - Date.now() < 72e6 ? { hour: "2-digit", minute: "2-digit" } : { weekday: "long", hour: "2-digit", minute: "2-digit" }) });
    const left = w.left !== null ? t("{left} of {limit} left", { left: short(w.left), limit: short(w.limit ?? 0) }) : used !== null ? t("{n}% left", { n: Math.round((1 - used) * 100) }) : { ok: t("There is room"), close: t("Almost used up"), reached: t("Used up") }[w.state];
    return h("div", { class: `window ${w.state}` }, h("div", {}, h("span", {}, t(WINDOWS[w.name] ?? w.name)), h("b", {}, left)),
      used !== null && h("meter", { min: 0, max: 1, value: used, "aria-label": t(WINDOWS[w.name] ?? w.name) }), when && h("small", {}, when));
  }

  drawLook() {
    const { look, language: chosen } = this.app.state.preferences;
    const change = (part) => this.app.prefer({ look: { ...this.app.state.preferences.look, ...part } });
    const flip = (name, title, about) => h("label", { class: "switch" }, h("input", { type: "checkbox", id: `look-${name}`, checked: look[name], onchange: (e) => change({ [name]: e.target.checked }) }), h("span", {}, title, h("small", {}, about)));
    const names = { white: t("White"), black: t("Black"), purple: t("Purple"), blue: t("Blue"), cyan: t("Cyan"), custom: t("Your colour") };
    const own = h("input", { type: "color", id: "theme-color", value: look.color, "aria-label": t("Your colour"), onchange: (e) => change({ theme: "custom", color: e.target.value }) });
    return [
      h("h3", {}, t("Theme")),
      h("div", { class: "themes", role: "radiogroup", "aria-label": t("Theme") }, Object.entries(names).map(([theme, name]) => {
        const { colours } = palette({ ...look, theme });
        const small = h("i", { "aria-hidden": "true" }, h("b"), h("b"), h("b"));
        for (const part of ["void", "lift", "edge-up", "chalk", "accent"]) small.style.setProperty(`--t-${part}`, colours[part]);
        return h("label", {}, h("input", { type: "radio", name: "theme", id: `theme-${theme}`, checked: look.theme === theme, onchange: () => change({ theme }) }), small, name);
      })),
      look.theme === "custom" && h("div", { class: "row own-colour" }, h("label", { class: "row" }, own, h("span", {}, t("Choose the colour"))),
        h("label", { class: "switch" }, h("input", { type: "checkbox", id: "theme-light", checked: look.light, onchange: (e) => change({ light: e.target.checked }) }), h("span", {}, t("Light background")))),
      h("p", { class: "dim" }, t("Text keeps enough contrast in every theme, also with your own colour.")),
      flip("dots", t("Dots on the background"), t("The grid that goes on as the floor of the 3D studio.")),
      flip("motion", t("Movement"), t("The figures at work, the sparks, the glow, and how everything new arrives.")),
      flip("names", t("Names of the areas"), t("Beside their pictures at the left, when the window is wide enough.")),
      flip("lean", t("Low-power mode"), t("For slow computers: no glow, no shadows in 3D, fewer pixels, and nothing moves.")),
      h("label", { class: "field narrow" }, h("span", {}, t("Language")), h("select", { id: "language", onchange: async (e) => {
        await this.app.prefer({ language: e.target.value });
        location.reload();
      } }, [["auto", t("Same as the system")], ["en", "English"], ["pt", "Português"]].map(([value, name]) => h("option", { value, selected: chosen === value }, name)))),
    ];
  }

  drawHelp() {
    const { version, update, preferences } = this.app.state;
    const look = async (event) => {
      const button = event.currentTarget;
      button.disabled = true;
      const found = await this.app.attempt(() => post("/api/update"));
      button.disabled = false;
      if (found && !found.update) toast(t("No newer version was found"));
      if (found) { this.app.state.update = found.update; this.draw(); }
    };
    return [
      h("section", { class: "folder" }, h("h3", {}, t("When something goes wrong")),
        h("p", { class: "dim" }, t("The report says which versions you have, which accounts can be reached and the last errors. You see it before you copy it.")),
        h("button", { class: "button", onclick: () => showReport(this.app) }, t("Copy an error report"))),
      h("section", { class: "folder" }, h("h3", {}, t("The tour")),
        h("p", { class: "dim" }, t("Shows every area of the app in a minute.")),
        h("button", { class: "button", onclick: () => this.app.showTour() }, t("See the tour again"))),
      h("section", { class: "folder" }, h("h3", {}, t("New versions")),
        h("p", { class: "dim" }, t("You have version {v}.", { v: version })),
        update && h("p", {}, t("Version {v} is out.", { v: update.version }), " ", outside(update.page, t("Open its page"))),
        h("label", { class: "switch" }, h("input", { type: "checkbox", id: "updates", checked: preferences.updates, onchange: (e) => this.app.prefer({ updates: e.target.checked }) }),
          h("span", {}, t("Tell me about new versions"), h("small", {}, t("Asks GitHub each time the app starts. Nothing is installed by itself.")))),
        h("button", { class: "button", onclick: look }, t("Look now"))),
    ];
  }

  drawSafety() {
    const { folders, preferences, home } = this.app.state;
    const line = (which, title, about, area) => h("section", { class: "folder" }, h("h3", {}, title), h("p", { class: "dim" }, about),
      folders[which] ? h("p", { class: "path" }, folders[which].path) : h("button", { class: "button", onclick: () => this.app.go(area) }, t("Choose a folder")),
      folders[which] && h("label", { class: "switch" }, h("input", { type: "checkbox", id: `agents-${which}`, checked: preferences[which].agents, onchange: (e) => this.app.prefer({ [which]: { ...this.app.state.preferences[which], agents: e.target.checked } }) }),
        h("span", {}, t("The agents may read it, and change it after asking you"))));
    return [
      line("vault", t("Obsidian vault"), t("What an agent reads there is sent to the provider that answers."), "vault"),
      line("code", t("Code folder"), t("The same is true for the files of this folder."), "code"),
      h("section", { class: "folder" }, h("h3", {}, t("Where everything is")), h("p", { class: "dim" }, t("Projects, conversations and settings stay on this computer. Forge Studio collects nothing.")),
        h("p", { class: "path" }, home), h("button", { class: "button", onclick: () => this.app.reveal(home) }, t("Show the folder"))),
    ];
  }
}
