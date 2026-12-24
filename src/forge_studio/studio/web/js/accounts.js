// Connecting Claude, ChatGPT and the other providers, and who does what in a team.

import { VENDORS, isReady, nameOf } from "./agents.js";
import { call, get, post } from "./api.js";
import { dialog, h, icon, outside, toast } from "./dom.js";
import { t } from "./i18n.js";

const USAGE = "https://chatgpt.com/settings/usage";

export class Accounts {
  /** `redraw` draws the page again after a list of models came. */
  constructor(app, redraw) {
    this.app = app;
    this.redraw = redraw;
    this.models = {}; // agent + connection -> list
    this.looking = {}; // agent -> "way" or "answer" while its connection is tried
  }

  prefer(change) {
    return this.app.prefer(change);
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
      const check = h("button", { class: "button main", onclick: () => this.look("claude") }, t("Check again"));
      if (code.signed_in) {
        // The steps below say it all.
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
    if (account.via === "key" ? account.key.source : code.signed_in) {
      parts.push(this.connection("claude", account, [
        account.via === "account" && [true, t("Claude Code {v} is installed", { v: code.version ?? "" })],
        [true, account.via === "account" ? t("Signed in") : t("There is a key")],
      ]));
    }
    if (account.ready && account.reach?.ok) parts.push(this.model("claude", account));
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
        plan.email && h("p", { class: "dim" }, plan.email),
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
    if (account.via === "account" || account.key.source) {
      parts.push(this.connection("chatgpt", account, [
        account.via === "account" ? [plan.signed_in, plan.signed_in ? t("Signed in") : t("Not signed in yet")] : [true, t("There is a key")],
      ]));
    }
    if (account.ready && account.reach?.ok) parts.push(this.model("chatgpt", account));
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

  // --- the connection ---

  /** Try the way to a service again, or ask its model for one word. */
  async look(agent, answer = false) {
    if (this.looking[agent]) return;
    this.looking[agent] = answer ? "answer" : "way";
    this.redraw();
    await this.app.attempt(() => post(`/api/accounts/${agent}/check`, { answer }));
    delete this.looking[agent];
    this.redraw();
  }

  /** Without the proxies and addresses that are set on this computer. */
  async goStraight(agent) {
    await this.app.prefer({ direct: true });
    await this.look(agent);
  }

  /** What works from this computer to the model, step by step, and what is in the way. */
  connection(agent, account, steps) {
    const { reach } = account;
    const name = nameOf(agent);
    const looking = this.looking[agent];
    if (!reach && !looking) queueMicrotask(() => this.look(agent)); // the first look needs no click
    const line = (state, text) => h("li", { class: state }, icon(state === "met" ? "check" : state === "failed" ? "close" : "dots"), h("span", {}, text));
    const reached = !reach || looking ? null : reach.answered || reach.ok;
    return h("div", { class: "connection", role: "group", "aria-label": t("Connection of {name}", { name }) },
      h("ul", {}, steps.filter(Boolean).map(([ok, text]) => line(ok ? "met" : "open", text)),
        reached === null ? line("open", t("Trying the connection…")) : line(reached ? "met" : "failed", reached ? t("{name} can be reached", { name }) : t("No connection to {name}", { name })),
        reached && account.ready && line(reach.answered ? "met" : "open", reach.answered ? t("{model} answered", { model: reach.answered }) : t("No answer asked for yet"))),
      reach && !looking && !reach.ok && h("div", { class: "problem" }, h("p", {}, t(reach.message)), reach.hint && h("p", { class: "dim" }, t(reach.hint)),
        reach.setting && h("button", { class: "button", title: t("Only inside Forge Studio. The settings of this computer stay as they are."), onclick: () => this.goStraight(agent) }, t("Ignore this setting here"))),
      reach && !looking && reach.notes.map((note) => h("p", { class: "dim" }, t(note))),
      h("div", { class: "row" },
        h("button", { class: reach && !reach.ok ? "button main" : "button", disabled: Boolean(looking), onclick: () => this.look(agent) }, reach && !reach.ok ? t("Try again") : t("Check again")),
        account.ready && reach?.ok && h("button", { class: "button", disabled: Boolean(looking), title: t("Uses a very small part of your plan or key."), onclick: () => this.look(agent, true) }, t("Ask for a test answer"))));
  }

  // --- shared ---

  key(agent, account, optional = false) {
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
    } }, h("label", { class: "field" }, h("span", {}, optional ? t("API key, if it needs one") : t("API key")), input), h("button", { class: "button main" }, t("Save the key")));
  }

  listed(agent, at) {
    if (!this.models[at]) {
      this.models[at] = [];
      get(`/api/accounts/${agent}/models`).then(({ models }) => { this.models[at] = Object.assign(models, { none: !models.length }); }, (error) => { this.models[at].problem = error; }).then(() => this.redraw());
    }
    return this.models[at];
  }

  model(agent, account) {
    const listed = this.listed(agent, `${agent} ${account.via} ${account.account.email ?? ""}`);
    const chosen = this.app.state.preferences[agent].model;
    return this.pick(agent, listed, chosen, t("The account’s default"), (model) => this.prefer({ [agent]: { via: account.via, model } }));
  }

  pick(agent, listed, chosen, nothing, choose) {
    const known = [...listed];
    if (chosen && !known.some((m) => m.id === chosen)) known.push({ id: chosen, name: chosen });
    return h("label", { class: "field" }, h("span", {}, t("Model")),
      h("select", { id: `model-${agent}`, onchange: (e) => choose(e.target.value || null) },
        h("option", { value: "" }, nothing), known.map((m) => h("option", { value: m.id, selected: m.id === chosen }, m.name))));
  }

  // --- the other providers ---

  /** One line that opens. Ready ones say so. */
  provider(about, open) {
    const { id, name, kind, note, page, variable, source, ready } = about;
    const chosen = this.app.state.preferences.providers[id] ?? {};
    const change = (part) => this.prefer({ providers: { ...this.app.state.preferences.providers, [id]: { tools: "few", ...chosen, ...part } } });
    const reachable = kind === "local" || kind === "own" ? Boolean(chosen.address || kind === "local") : Boolean(source);
    const body = h("div", { class: "provider-body" });
    if (open.has(id)) body.append(...this.providerForm(about, chosen, change, reachable));
    return h("details", { class: "provider", id: `provider-${id}`, open: open.has(id), ontoggle: (e) => {
      if (e.target.open === open.has(id)) return;
      if (e.target.open) open.add(id);
      else open.delete(id);
      this.redraw();
    } }, h("summary", {}, h("i", { class: ready ? "dot on" : "dot off" }), h("b", {}, name), h("span", { class: "dim" }, note && t(note)),
      h("span", { class: "size" }, ready ? chosen.model : source ? t("choose a model") : ""), icon("down")), body);
  }

  providerForm({ id, kind, page, variable, source, address }, chosen, change, reachable) {
    const parts = [];
    if (kind === "local" || kind === "own") {
      const at = h("input", { type: "text", id: `address-${id}`, value: chosen.address ?? address, placeholder: "http://localhost:8000/v1", spellcheck: "false" });
      parts.push(h("form", { class: "inline-form", onsubmit: (e) => { e.preventDefault(); this.forget(id); change({ address: at.value.trim() || null }); } },
        h("label", { class: "field" }, h("span", {}, t("Address")), at), h("button", { class: "button" }, t("Use this address"))));
    }
    if (kind !== "local") {
      parts.push(this.key(id, { key: { source, variable } }, kind === "own"));
      if (page && !source) parts.push(h("p", {}, outside(page, t("Make a key on their site"))));
    } else parts.push(h("p", {}, outside(page, t("Get the program"))));
    if (reachable) {
      const listed = this.listed(id, `${id} ${chosen.address ?? ""} ${source ?? ""}`);
      if (listed.problem) {
        parts.push(h("p", { class: "bad" }, t(listed.problem.message), " ", listed.problem.hint && t(listed.problem.hint)),
          h("button", { class: "button", onclick: () => { this.forget(id); this.redraw(); } }, t("Try again")), this.byHand(id, chosen, change));
      } else {
        parts.push(listed.none ? this.byHand(id, chosen, change) : this.pick(id, listed, chosen.model, t("Choose a model"), (model) => change({ model })));
        parts.push(h("label", { class: "field" }, h("span", {}, t("Tools it may see")),
          h("select", { onchange: (e) => change({ tools: e.target.value }) }, [["few", t("A few, for small models")], ["core", t("The usual ones")], ["all", t("Many, for strong models")]]
            .map(([value, name]) => h("option", { value, selected: (chosen.tools ?? "few") === value }, name)))));
      }
    }
    return parts;
  }

  /** For a server that does not say which models it has. */
  byHand(id, chosen, change) {
    const name = h("input", { type: "text", id: `model-${id}`, value: chosen.model ?? "", spellcheck: "false", autocomplete: "off" });
    return h("form", { class: "inline-form", onsubmit: (e) => { e.preventDefault(); change({ model: name.value.trim() || null }); } },
      h("label", { class: "field" }, h("span", {}, t("Name of the model, as their site writes it")), name), h("button", { class: "button" }, t("Use this model")));
  }

  forget(id) {
    for (const at of Object.keys(this.models)) if (at.startsWith(`${id} `)) delete this.models[at];
  }

  async busy(event, work) {
    const button = event.target.closest("button");
    button.disabled = true;
    await this.app.attempt(work);
    button.disabled = false;
  }

  // --- the team ---

  team() {
    const { accounts, preferences: { team } } = this.app.state;
    const agents = [...Object.keys(VENDORS), ...accounts.providers.filter((p) => p.ready || Object.values(team).includes(p.id)).map((p) => p.id)];
    const change = (part) => this.prefer({ team: { ...this.app.state.preferences.team, ...part } });
    const seat = (role, title, about, optional) => h("div", { class: "seat" }, h("div", {}, h("b", {}, title), h("p", {}, about)),
      h("select", { id: `seat-${role}`, "aria-label": title, onchange: (e) => change({ [role]: e.target.value || null }) },
        agents.map((id) => h("option", { value: id, selected: team[role] === id }, isReady(accounts, id) ? nameOf(id) : t("{name} (not connected)", { name: nameOf(id) }))),
        optional && h("option", { value: "", selected: !team[role] }, t("Nobody"))));
    return [h("div", { class: "seats" },
      seat("planner", t("Plans"), t("Looks at your request and writes the steps."), true),
      seat("builder", t("Builds"), t("Makes and changes the objects."), false),
      seat("reviewer", t("Reviews"), t("Looks from several sides and asks for changes."), true)),
    h("label", { class: "field narrow" }, h("span", {}, t("Rounds of building and reviewing, at most")),
      h("select", { id: "rounds", onchange: (e) => change({ rounds: Number(e.target.value) }) },
        [1, 2, 3, 4, 5].map((n) => h("option", { value: String(n), selected: team.rounds === n }, String(n))))),
    h("p", { class: "dim" }, t("More rounds use more of your plans. The team stops as soon as the reviewer approves."))];
  }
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
