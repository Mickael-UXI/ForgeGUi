// Connecting Claude and ChatGPT, and who does what in a team.

import { call, get, post } from "./api.js";
import { AGENTS } from "./chat.js";
import { dialog, h, icon, toast } from "./dom.js";
import { language, t } from "./i18n.js";

const USAGE = "https://chatgpt.com/settings/usage";
const outside = (href, text, cls) => h("a", { href, class: cls, target: "_blank", rel: "noreferrer noopener" }, text);

export class Accounts {
  constructor(app) {
    this.app = app;
    this.box = null;
    this.models = {}; // agent + connection -> list, or an error message
  }

  open() {
    if (this.box) return;
    this.body = h("div");
    this.box = dialog(t("Accounts"), this.body, { close: t("Close"), onclose: () => { this.box = null; } });
    this.draw();
  }

  /** Called whenever accounts or preferences change. Keeps a half-typed key. */
  draw() {
    if (!this.box) return;
    const typed = Object.fromEntries([...this.body.querySelectorAll("input[type=password]")].map((i) => [i.id, i.value]));
    const focus = document.activeElement?.id;
    const { accounts, preferences } = this.app.state;
    const speech = h("select", { id: "language", onchange: async (e) => {
      await this.prefer({ language: e.target.value });
      location.reload();
    } }, [["auto", t("Same as the system")], ["en", "English"], ["pt", "Português"]].map(([value, name]) =>
      h("option", { value, selected: preferences.language === value }, name)));
    this.body.replaceChildren(
      h("div", { class: "accounts" }, this.claude(accounts.claude), this.chatgpt(accounts.chatgpt)),
      h("div", { class: "fineprint" },
        h("p", {}, t("Keys go into your system’s password store. Forge Studio sends your messages, the scene’s details and previews only to the account you choose here.")),
        h("div", { class: "row" }, h("label", { for: "language" }, t("Language")), h("div", {}, speech))));
    for (const [id, value] of Object.entries(typed)) {
      const input = this.body.querySelector(`#${id}`);
      if (input) input.value = value;
    }
    if (focus) this.body.querySelector(`#${CSS.escape(focus)}`)?.focus();
  }

  async prefer(change) {
    await this.app.attempt(() => call("PUT", "/api/preferences", { ...this.app.state.preferences, ...change }));
  }

  choice(agent, via, options) {
    return h("fieldset", { class: "choice" }, options.map(([value, name, about]) =>
      h("label", {}, h("input", { type: "radio", name: `via-${agent}`, id: `via-${agent}-${value}`, checked: via === value,
        onchange: () => this.prefer({ [agent]: { via: value, model: null } }) }), h("span", {}, name, h("small", {}, about)))));
  }

  // --- Claude ---

  claude(account) {
    const code = account.account;
    const parts = [h("h3", {}, "Claude"),
      this.choice("claude", account.via, [
        ["account", t("Your Claude plan"), t("Through Claude Code, Anthropic’s own program, on this computer.")],
        ["key", t("An Anthropic API key"), t("Billed by use, separate from a plan.")],
      ])];
    if (account.via === "key") parts.push(this.key("claude", account));
    else {
      const check = h("button", { class: "button main", onclick: (e) => this.busy(e, () => post("/api/accounts/claude/check")) }, t("Check again"));
      if (code.signed_in) {
        parts.push(h("div", { class: "state" }, ready(t("Connected through Claude Code {v}", { v: code.version ?? "" }))));
      } else if (!code.checked) parts.push(h("p", { class: "dim" }, t("Looking for Claude Code…")));
      else {
        parts.push(h("div", { class: "state" },
          h("ol", { class: "steps" },
            !code.installed && h("li", {}, outside(code.install_page, t("Install Claude Code"))),
            h("li", {}, h("p", {}, t("Sign in once, in a terminal:")), command(code.sign_in_command)),
            h("li", {}, t("Come back here."))),
          check));
      }
    }
    if (account.ready) parts.push(this.model("claude", account));
    return h("section", { class: "account claude" }, parts);
  }

  // --- ChatGPT ---

  chatgpt(account) {
    const plan = account.account;
    const parts = [h("h3", {}, "ChatGPT"),
      this.choice("chatgpt", account.via, [
        ["account", t("Your ChatGPT plan"), t("Eligible requests use what your plan or credits include.")],
        ["key", t("An OpenAI API key"), t("Billed by use, separate from a plan.")],
      ])];
    if (account.via === "key") parts.push(this.key("chatgpt", account));
    else if (plan.signed_in) {
      parts.push(h("div", { class: "state" },
        ready(plan.email ?? t("Connected")),
        !plan.plan_allowed && h("p", { class: "bad" }, t("This sign-in does not include the use of your plan. Sign in again and allow it.")),
        h("div", { class: "row" },
          !plan.plan_allowed && this.signIn(null),
          outside(USAGE, t("Manage usage"), "button"),
          h("button", { class: "button", onclick: (e) => this.busy(e, async () => {
            const { confirmed } = await post("/api/accounts/chatgpt/sign-out");
            if (!confirmed) toast(t("Signed out on this computer. OpenAI could not be told; you can also disconnect the app in ChatGPT’s settings."), { bad: true });
          }) }, t("Sign out"))),
        h("button", { class: "link", onclick: (e) => this.start(e, "new") }, t("Use another account"))));
    } else {
      parts.push(h("div", { class: "state" }, this.signIn(null),
        plan.email && h("p", { class: "dim" }, t("Last used: {email}", { email: plan.email })),
        (plan.email || plan.others.length > 0) && h("button", { class: "link", onclick: (e) => this.start(e, "new") }, t("Use another account"))));
    }
    if (account.via === "account" && plan.others.length) {
      parts.push(h("div", { class: "state" }, plan.others.map((o) =>
        h("button", { class: "link", onclick: (e) => this.start(e, o.id) }, t("Change to {email}", { email: o.email ?? t("the other account") })))));
    }
    if (account.ready) parts.push(this.model("chatgpt", account));
    return h("section", { class: "account chatgpt" }, parts);
  }

  signIn(account) {
    return h("button", { class: "button chatgpt", "data-oai-siwc-button": true, onclick: (e) => this.start(e, account) },
      icon("openai"), t("Continue with ChatGPT"));
  }

  start(event, account) {
    return this.busy(event, async () => {
      const { opened, address } = await post("/api/accounts/chatgpt/sign-in", { account });
      if (opened) toast(t("Finish signing in in your browser."));
      else toast(t("Open this page in your browser to sign in."), { action: outside(address, t("Open"), "button") });
    });
  }

  signedIn(event) {
    if (!event.ok) return toast(t(event.message), { hint: event.hint && t(event.hint), bad: true });
    const { account } = this.app.state.accounts.chatgpt;
    if (account.welcomed || !account.plan_allowed) return toast(t("ChatGPT is connected"));
    const box = dialog(t("You’re using your ChatGPT plan"), h("div", { class: "dialog-body" },
      h("p", {}, t("Eligible requests in Forge Studio use your ChatGPT plan. You can manage this in ChatGPT settings.")),
      h("div", { class: "row end" }, h("button", { class: "button main", onclick: () => box.close() }, t("Got it")))),
    { size: "small", close: t("Close"), onclose: () => post("/api/accounts/chatgpt/welcomed").catch(() => {}) });
  }

  // --- shared ---

  key(agent, account) {
    const { source, variable } = account.key;
    if (source === "environment") return h("div", { class: "state" }, ready(t("Uses the key in {name}", { name: variable })));
    if (source) {
      return h("div", { class: "state" }, ready(t("A key is saved")),
        h("button", { class: "button", onclick: (e) => this.busy(e, () => call("DELETE", `/api/accounts/${agent}/key`)) }, t("Remove the key")));
    }
    const input = h("input", { type: "password", id: `key-${agent}`, autocomplete: "off", spellcheck: "false" });
    return h("form", { class: "state", onsubmit: (e) => {
      e.preventDefault();
      if (input.value.trim()) this.busy({ target: e.submitter }, async () => {
        const { value } = input;
        await call("PUT", `/api/accounts/${agent}/key`, { key: value });
        input.value = "";
      });
    } }, h("label", { class: "field" }, h("span", {}, t("API key")), input), h("button", { class: "button main" }, t("Save the key")));
  }

  model(agent, account) {
    const at = `${agent} ${account.via} ${account.account.email ?? ""}`;
    const listed = this.models[at];
    if (!listed) {
      this.models[at] = [];
      get(`/api/accounts/${agent}/models`).then(({ models }) => { this.models[at] = models; }, () => {}).then(() => this.draw());
    }
    const chosen = this.app.state.preferences[agent].model;
    const known = [...(listed ?? [])];
    if (chosen && !known.some((m) => m.id === chosen)) known.push({ id: chosen, name: chosen });
    return h("label", { class: "field" }, h("span", {}, t("Model")),
      h("select", { id: `model-${agent}`, onchange: (e) => this.prefer({ [agent]: { via: account.via, model: e.target.value || null } }) },
        h("option", { value: "" }, t("The account’s default")),
        known.map((m) => h("option", { value: m.id, selected: m.id === chosen }, m.name))));
  }

  async busy(event, work) {
    const button = event.target.closest("button");
    button.disabled = true;
    await this.app.attempt(work);
    button.disabled = false;
  }

  // --- the team ---

  team() {
    const { team } = this.app.state.preferences;
    const ready = this.app.state.accounts;
    const change = async (part) => {
      await this.prefer({ team: { ...this.app.state.preferences.team, ...part } });
    };
    const seat = (role, title, about, optional) => {
      const bar = h("div", { class: `bar ${team[role] ?? ""}` });
      const select = h("select", { "aria-label": title, onchange: (e) => {
        bar.className = `bar ${e.target.value}`;
        change({ [role]: e.target.value || null });
      } }, Object.entries(AGENTS).map(([id, name]) => h("option", { value: id, selected: team[role] === id },
        ready[id].ready ? name : t("{name} (not connected)", { name }))),
      optional && h("option", { value: "", selected: !team[role] }, t("Nobody")));
      return h("div", { class: "seat" }, bar, h("div", {}, h("b", {}, title), h("p", {}, about)), select);
    };
    const box = dialog(t("The team"), h("div", { class: "dialog-body" },
      h("div", { class: "seats" },
        seat("planner", t("Plans"), t("Looks at your request and writes the steps."), true),
        seat("builder", t("Builds"), t("Makes and changes the objects."), false),
        seat("reviewer", t("Reviews"), t("Looks from several sides and asks for changes."), true)),
      h("label", { class: "field" }, h("span", {}, t("Rounds of building and reviewing, at most")),
        h("select", { onchange: (e) => change({ rounds: Number(e.target.value) }) },
          [1, 2, 3, 4, 5].map((n) => h("option", { value: String(n), selected: team.rounds === n }, String(n))))),
      h("p", { class: "dim" }, t("More rounds use more of your plans. The team stops as soon as the reviewer approves.")),
      h("div", { class: "row end" }, h("button", { class: "button main", onclick: () => box.close() }, t("Done")))),
    { size: "small", close: t("Close") });
  }
}

export function teamInWords({ planner, builder, reviewer }) {
  const say = { planner: t("{name} plans"), builder: t("{name} builds"), reviewer: t("{name} reviews") };
  const parts = Object.entries({ planner, builder, reviewer }).filter(([, who]) => who)
    .map(([role, who]) => say[role].replace("{name}", AGENTS[who]));
  return new Intl.ListFormat(language, { type: "conjunction" }).format(parts) + ".";
}

const ready = (text) => h("p", { class: "row" }, icon("check"), h("span", {}, text));

function command(text) {
  return h("div", { class: "command" }, h("code", {}, text),
    h("button", { class: "button", type: "button", onclick: async (e) => {
      const button = e.target.closest("button");
      try {
        await navigator.clipboard.writeText(text);
        button.textContent = t("Copied");
      } catch {
        getSelection().selectAllChildren(button.previousSibling);
      }
    } }, t("Copy")));
}
