// Signing in with Discord. The app stays locked until somebody is signed in (when sign-in is set up).

import { post } from "./api.js";
import { byId, fill, h, icon, outside, toast, toggleMenu } from "./dom.js";
import { language, setLanguage, t } from "./i18n.js";
import { showReport } from "./report.js";
import { wear } from "./themes.js";

/** The avatar, or the first letters of the name when there is no picture. */
function face(person, big = false) {
  const box = h("span", { class: big ? "face big" : "face", "aria-hidden": "true" }, [...person.name.trim()].slice(0, 2).join("").toUpperCase() || "?");
  if (person.picture) {
    const picture = h("img", { alt: "", src: `/api/cloud/avatar?v=${person.picture}` });
    picture.onload = () => fill(box, picture); // until then, and without one, the letters stay
  }
  return box;
}

const say = (error) => toast(t(error.message), { hint: error.hint && t(error.hint), bad: true });

/** The screen before the sign-in. The app behind it is not even built. */
export function showGate(app) {
  const { look, language: chosen } = app.state.preferences;
  setLanguage(chosen);
  wear(look);
  document.documentElement.dataset.motion = look.motion && !look.lean ? "on" : "off";
  document.documentElement.classList.toggle("dots", look.dots);
  const gate = new Gate(app, byId("app"));
  const events = new EventSource(`/api/events?after=${app.state.seq}`);
  events.onmessage = ({ data }) => {
    const event = JSON.parse(data);
    if (event.kind === "reset") location.reload();
    if (event.kind !== "cloud") return;
    app.state.cloud = event.cloud;
    if (event.cloud.inside) location.reload(); // now the whole app
    else gate.draw();
  };
}

class Gate {
  constructor(app, root) {
    this.app = app;
    this.root = root;
    this.busy = false;
    this.address = null; // when no browser could be opened
    root.className = "lock";
    root.hidden = false;
    this.draw();
  }

  /** Run something once at a time; its problem is part of the screen, not a message that passes. */
  async run(work) {
    this.busy = true;
    this.draw();
    try {
      await work();
    } catch (error) {
      if (!this.app.state.cloud.problem) say(error);
    }
    this.busy = false;
    this.draw();
  }

  signIn() {
    return this.run(async () => {
      const { opened, address } = await post("/api/cloud/sign-in");
      this.address = opened ? null : address;
    });
  }

  again() {
    return this.run(async () => {
      this.app.state.cloud = await post("/api/cloud/retry");
      if (this.app.state.cloud.inside) location.reload();
    });
  }

  draw() {
    const { cloud } = this.app.state;
    const parts = cloud.waiting ? this.waiting() : this.asking(cloud);
    fill(this.root, h("main", { class: "lock-card" }, h("div", { class: "lock-mark" }, icon("anvil")), h("h1", {}, "Forge Studio"), parts));
  }

  waiting() {
    return [
      h("p", { role: "status" }, this.address ? t("Open this page in your browser to sign in.") : t("Finish signing in in the browser that opened.")),
      this.address ? outside(this.address, t("Open"), "button discord big-button") : h("span", { class: "spin" }),
      h("button", { class: "button", onclick: () => post("/api/cloud/cancel").catch(say) }, t("Cancel")),
    ];
  }

  /** An old version that whoever runs this Forge Studio does not support any more. */
  updating({ problem, update }) {
    return [
      h("div", { role: "alert" }, h("p", {}, h("b", {}, t(problem.message))), h("p", {}, t(problem.hint))),
      h("p", { class: "fine" }, t("You have version {v}. Version {n} or newer works.", { v: update.yours, n: update.needs })),
      outside(update.page, t("Get the new version"), "button main big-button"),
      h("div", { class: "links" },
        h("button", { class: "link", disabled: this.busy, onclick: () => this.again() }, t("Look again")),
        h("button", { class: "link", onclick: () => showReport(this) }, t("Error report"))),
    ];
  }

  asking(cloud) {
    const { problem, person, offline } = cloud;
    if (problem?.code === "outdated") return this.updating(cloud);
    const banned = problem?.code === "banned";
    const away = problem?.code === "too_long"; // signed in, but not seen for too long
    const why = away && offline ? offline : problem;
    const signIn = (label) => h("button", { class: "button discord big-button", disabled: this.busy, onclick: () => this.signIn() }, icon("discord"), label);
    const again = () => h("button", { class: "button main big-button", disabled: this.busy, onclick: () => this.again() }, t("Try again"));
    return [
      person && h("div", { class: "row" }, face(person), h("b", {}, person.name)),
      problem ? h("div", { role: "alert" }, h("p", { class: "bad" }, t(problem.message)),
        problem.hint && h("p", {}, banned ? problem.hint : t(problem.hint)),
        why !== problem && h("p", {}, t(why.message), " ", why.hint && t(why.hint)))
        : h("p", {}, t("Sign in with Discord to open the app.")),
      banned && problem.until && h("p", {}, t("Until {when}", { when: new Date(problem.until).toLocaleString(language) })),
      banned || away ? again() : signIn(problem ? t("Try again with Discord") : t("Continue with Discord")),
      !problem && h("p", { class: "fine" }, t("Forge Studio sees your Discord name, picture and e-mail address, and adds you to its Discord server.")),
      problem && h("div", { class: "links" },
        person && h("button", { class: "link", onclick: signOut }, t("Sign out")),
        h("button", { class: "link", onclick: () => showReport(this) }, t("Error report"))),
    ];
  }

  async attempt(work) {
    try {
      return await work();
    } catch (error) {
      say(error);
      return null;
    }
  }
}

/** Who is signed in, at the foot of the rail. */
export function profileChip(app, named) {
  const person = app.state.cloud?.person;
  if (!person) return null;
  const button = h("button", { class: "profile", title: person.name, "aria-label": t("Your account"), "aria-expanded": "false",
    onclick: () => toggleMenu(button, about(app.state.cloud), { up: true }) }, face(person), named && h("span", {}, person.name));
  return h("div", { class: "profile-place" }, button);
}

/** Said while the app is open: it goes on, and the next start asks for the update. */
export function lastTime(app) {
  const { update } = app.state.cloud ?? {};
  if (!update || app.warned === update.needs) return;
  app.warned = update.needs;
  toast(t("This version works until you close it"), { hint: t("Then Forge Studio asks for version {v} or newer.", { v: update.needs }), action: outside(update.page, t("Get the new version"), "button") });
}

function about({ person, offline, days_left: days, server, update }) {
  const role = { admin: t("Administrator"), moderator: t("Moderator") }[person.role];
  return [
    h("div", { class: "profile-head" }, face(person, true), h("b", {}, person.name), role && h("small", {}, role),
      person.muted && h("small", { class: "bad" }, t("You are muted in the marketplace.")),
      update && h("small", { class: "bad" }, t("This version works until you close it"), ". ", outside(update.page, t("Get the new version"))),
      offline && h("small", {}, t("No connection to your account. The app keeps working for {n} more days.", { n: days })),
      server && !server.joined && h("small", {}, t(server.message), " ", t(server.hint))),
    h("hr"),
    h("button", { onclick: signOut }, icon("out"), t("Sign out")),
  ];
}

async function signOut() {
  try {
    await post("/api/cloud/sign-out");
    location.reload();
  } catch (error) {
    say(error);
  }
}
