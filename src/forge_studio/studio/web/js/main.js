// Puts the parts together: the state from the server, its events, the areas and the conversation.

import { learn, readyOnes } from "./agents.js";
import { Problem, call, get, post, tool } from "./api.js";
import { Chat } from "./chat.js";
import { Composer } from "./composer.js";
import { lastTime, profileChip, showGate } from "./cloud.js";
import { byId, closeMenu, fill, h, icon, keepClicks, outside, toast } from "./dom.js";
import { setLanguage, t } from "./i18n.js";
import { achievementName, medal } from "./medals.js";
import { BLOW, move, slide, sparks, spread } from "./motion.js";
import { Pulse } from "./pulse.js";
import { showReport } from "./report.js";
import { still } from "./sprites.js";
import { Tabs } from "./tabs.js";
import { wear } from "./themes.js";
import { Tour } from "./tour.js";

// Areas are loaded when they are opened for the first time. `talk`: the conversation fits beside it.
const ABOVE = 8; // so many of them stand at the top of the rail, the others at its foot
const AREAS = {
  studio: { icon: "cube", name: "3D studio", talk: true, load: () => import("./areas/studio.js") },
  infinity: { icon: "infinity", name: "ForgeInfinity", load: () => import("./areas/infinity.js") },
  room: { icon: "team", name: "Agents’ workshop", load: () => import("./areas/room.js") },
  sound: { icon: "wave", name: "Sounds and music", talk: true, load: () => import("./areas/sound.js") },
  pixels: { icon: "pixels", name: "Sprites and effects", talk: true, load: () => import("./areas/pixels.js") },
  interface: { icon: "screen", name: "Game screens", talk: true, load: () => import("./areas/interface.js") },
  covers: { icon: "picture", name: "Covers and pictures", talk: true, load: () => import("./areas/covers.js") },
  video: { icon: "film", name: "Videos", talk: true, load: () => import("./areas/video.js") },
  roblox: { icon: "blocks", name: "Roblox", load: () => import("./areas/roblox.js") },
  code: { icon: "code", name: "Code", talk: true, load: () => import("./areas/code.js") },
  vault: { icon: "vault", name: "Obsidian vault", talk: true, load: () => import("./areas/vault.js") },
  market: { icon: "stall", name: "Marketplace", load: () => import("./areas/market.js") },
  staff: { icon: "shield", name: "Moderation", staff: true, load: () => import("./areas/staff.js") },
  journey: { icon: "flame", name: "Journey", load: () => import("./areas/journey.js") },
  skills: { icon: "skill", name: "Skills", load: () => import("./areas/skills.js") },
  settings: { icon: "gear", name: "Settings", load: () => import("./areas/settings.js") },
};

const PUSHES = matchMedia("(min-width: 1100px)"); // the open side bar moves the page; in a smaller window it lies over it

const isGroup = (value) => value !== null && typeof value === "object" && !Array.isArray(value);

/** The parts of `now` that are not like that in `before`. */
const news = (before, now) => Object.fromEntries(Object.entries(now)
  .filter(([key, value]) => JSON.stringify(value) !== JSON.stringify(before?.[key]))
  .map(([key, value]) => [key, isGroup(value) && isGroup(before?.[key]) ? news(before[key], value) : value]));

class App {
  constructor() {
    this.area = "home";
    this.areas = {}; // name -> the running area
    this.tour = null;
    this.talk = true; // whether the conversation is shown beside an area
    this.drawer = false; // whether the side bar lies over the page
  }

  async start() {
    keepClicks();
    this.state = await get("/api/state");
    if (this.state.cloud?.required && !this.state.cloud.inside) return showGate(this);
    setLanguage(this.state.preferences.language);
    learn(this.state.accounts);
    this.dress();
    this.chat = new Chat(this);
    this.composer = new Composer(this);
    this.tabs = new Tabs(this);
    this.fold = h("button", { class: "quiet square", id: "fold", onclick: () => this.openRail(!this.railOpen) }, icon("bar"));
    byId("app").hidden = false;
    this.drawRail();
    PUSHES.addEventListener("change", () => this.closeDrawer() || this.drawRail());
    document.addEventListener("pointerdown", (event) => !byId("rail").contains(event.target) && !this.fold.contains(event.target) && this.closeDrawer());
    document.addEventListener("keydown", (event) => event.key === "Escape" && this.closeDrawer());
    this.listen(this.state.seq);
    this.pulse = new Pulse(this);
    const last = this.state.run?.conversation ?? this.tabs.open.at(-1) ?? null;
    await this.attempt(() => this.open(last));
    byId("write")?.focus();
    if (!this.state.preferences.toured) this.showTour();
  }

  showTour() {
    this.tour ??= new Tour(this);
  }

  /** Do something that can fail, and say so when it does. */
  async attempt(work) {
    try {
      return await work();
    } catch (error) {
      if (!(error instanceof Problem)) console.error(error);
      const connect = ["connect", "retry"].includes(error.action) && this.area !== "settings";
      toast(error instanceof Problem ? t(error.message) : t("Something went wrong in this window."), {
        hint: error.hint && t(error.hint), bad: true,
        action: connect ? h("button", { class: "button", onclick: () => this.openAccounts() }, t("Open accounts"))
          : !(error instanceof Problem) && h("button", { class: "button", onclick: () => showReport(this) }, t("Error report")),
      });
      return undefined;
    }
  }

  // --- the look ---

  dress() {
    const { look } = this.state.preferences;
    const { dots, motion, lean } = look;
    const root = document.documentElement;
    root.dataset.motion = motion && !lean ? "on" : "off";
    root.toggleAttribute("data-lean", lean);
    const worn = `${look.theme} ${look.light}`;
    if (this.worn && this.worn !== worn) spread(() => wear(look));
    else wear(look);
    this.worn = worn;
    root.classList.toggle("dots", dots);
  }

  /** Whether the side bar shows the names of the areas. */
  get railOpen() {
    return PUSHES.matches ? this.state.preferences.look.names : this.drawer;
  }

  openRail(open) {
    if (PUSHES.matches) return this.prefer({ look: { ...this.state.preferences.look, names: open } });
    this.drawer = open;
    return this.drawRail();
  }

  /** True when there was one to close. */
  closeDrawer() {
    if (!this.drawer) return false;
    this.drawer = false;
    this.drawRail();
    return true;
  }

  drawRail() {
    const { run } = this.state;
    const asking = this.chat.asking;
    const rail = byId("rail");
    const names = this.railOpen;
    const held = document.activeElement === this.fold;
    const was = { wide: rail.offsetWidth, top: rail.querySelector("[aria-current]")?.offsetTop, over: rail.classList.contains("over") };
    const place = (name, about, mark) => h("button", { class: "place", title: !names && t(about.name), "aria-label": t(about.name), "data-area": name,
      "aria-current": this.area === name && "page", onclick: () => this.go(name) }, this.area === name && h("i", { class: "here" }), icon(about.icon), names && h("span", {}, t(about.name)), mark);
    const mark = asking ? h("span", { class: "mark", title: t("waits for you") }) : run ? h("span", { class: "mark busy", title: t("working") }) : null;
    const staff = ["moderator", "admin"].includes(this.state.cloud?.person?.role);
    const areas = Object.entries(AREAS).filter(([, about]) => staff || !about.staff);
    const fold = names ? t("Close the side bar") : t("Open the side bar");
    for (const [name, value] of Object.entries({ title: fold, "aria-label": fold, "aria-expanded": String(names) })) this.fold.setAttribute(name, value);
    rail.setAttribute("aria-label", t("Areas"));
    rail.classList.toggle("names", names);
    rail.classList.toggle("over", names && !PUSHES.matches);
    fill(rail,
      h("div", { class: "rail-top" },
        h("button", { class: "home", title: "Forge Studio", "aria-label": t("Start"), onclick: () => this.go("home") }, icon("anvil"), names && h("b", {}, "Forge Studio")),
        names && this.fold),
      h("div", { class: "rail-areas" },
        place("home", { icon: "chat", name: "Conversation" }, this.area !== "home" && mark),
        h("hr"),
        areas.slice(0, ABOVE).map(([name, about]) => place(name, about, name === "room" && this.area !== "room" && mark)),
        h("div", { class: "push" }),
        areas.slice(ABOVE).map(([name, about]) => place(name, about))),
      profileChip(this, names));
    if (!names) byId("tabs").prepend(this.fold);
    if (held) this.fold.focus();
    rail.querySelector("[aria-current]")?.scrollIntoView({ block: "nearest" });
    if (!still()) this.slideRail(rail, was);
  }

  /** The mark glides to the new area, and the page follows the rail when it opens or closes. Only
   * transforms move, so that the 3D view is laid out once and not at every step. */
  slideRail(rail, was) {
    const here = rail.querySelector(".here");
    const top = here?.parentElement.offsetTop;
    if (was.top !== undefined && top !== undefined && was.top !== top && was.wide === rail.offsetWidth) {
      here.animate([{ transform: `translateY(${was.top - top}px)` }, { transform: "none" }], { duration: 260, easing: "cubic-bezier(.3, 1.25, .5, 1)" });
      move(here.parentElement.querySelector(".icon"), { transform: "rotate(-18deg) scale(.7)" }, { ms: 380, ease: BLOW });
    }
    const grown = rail.offsetWidth - was.wide;
    if (!was.wide || !grown) return;
    const ease = { duration: 220, easing: "cubic-bezier(.2, .8, .3, 1)" };
    if (!was.over && !rail.classList.contains("over")) document.querySelector(".frame").animate([{ transform: `translateX(${-grown}px)` }, { transform: "none" }], ease);
    if (grown < 0) return;
    rail.animate([{ clipPath: `inset(0 ${grown}px 0 0 round 14px)` }, { clipPath: "inset(0 0 0 0 round 14px)" }], ease);
    for (const name of rail.querySelectorAll(".place > span, .profile > span, .home > b")) name.animate([{ opacity: 0, transform: "translateX(-10px)" }, { opacity: 1, transform: "none" }], ease);
  }

  // --- areas ---

  async go(name, part) {
    this.closeDrawer();
    const way = Math.sign(this.rank(name) - this.rank(this.area));
    const talk = this.area !== name && !byId("talk").hidden && byId("talk").getBoundingClientRect();
    if (this.area !== name) {
      this.areas[this.area]?.hide?.();
      this.area = name;
      this.lay();
      this.drawRail();
      this.tabs.draw();
    }
    if (name === "home") {
      if (way) this.arrive(byId("talk"), way);
      return byId("write")?.focus();
    }
    if (talk && !byId("talk").hidden) slide(byId("talk"), { left: talk.left, top: byId("talk").getBoundingClientRect().top });
    if (!this.areas[name]) {
      const { Area } = await AREAS[name].load();
      if (!this.areas[name]) { // a second click can be waiting for the same file
        const root = h("section", { id: `area-${name}`, hidden: true });
        byId("area").append(root);
        this.areas[name] = new Area(this, root);
      }
    }
    if (this.area !== name) return undefined; // another click was faster
    for (const section of byId("area").children) section.hidden = section.id !== `area-${name}`;
    if (way) this.arrive(byId(`area-${name}`), way);
    return this.areas[name].show?.(part);
  }

  rank(name) {
    return Object.keys(AREAS).indexOf(name); // the conversation stands above all: -1
  }

  /** An area comes from the side of the rail on which it lies: from below, or from above. */
  arrive(el, way) {
    move(el, { opacity: 0, transform: `translateY(${way * 28}px)` }, { ms: 260 });
  }

  /** Places: the area alone, the conversation alone, or both side by side. */
  lay() {
    const home = this.area === "home";
    const beside = this.canSplit && this.talk;
    byId("area").hidden = home;
    byId("talk").hidden = !home && !beside;
    byId("seam").hidden = !beside;
    byId("desk").classList.toggle("split", beside);
    this.chat.render();
    this.composer.draw();
  }

  get canSplit() {
    return this.area !== "home" && Boolean(AREAS[this.area].talk);
  }

  openAccounts(part = "accounts") {
    return this.go("settings", part);
  }

  /** Only what is new is sent: until the news of one change is back, this page knows the old settings. */
  prefer(change) {
    return this.attempt(() => call("PATCH", "/api/preferences", news(this.state.preferences, change)));
  }

  // --- conversations ---

  async open(id) {
    try {
      await this.chat.open(id);
    } finally {
      this.tabs.add(this.chat.id);
      this.composer.draw();
      this.drawRail();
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
      const before = state.stage;
      state.stage = stage;
      this.sceneChanged(before, stage);
    } else if (event.kind === "accounts") {
      state.accounts = event.accounts;
      learn(state.accounts);
      this.accountsChanged();
    } else if (event.kind === "preferences") {
      const rest = ({ level, tabs, ...others }) => JSON.stringify(others);
      const same = rest(state.preferences) === rest(event.preferences);
      state.preferences = { ...event.preferences, tabs: this.tabs.open };
      if (same) this.composer.drawLevel(); // the meter stays open while it is used
      else {
        this.dress();
        this.drawRail();
        this.accountsChanged();
      }
    } else if (event.kind === "sign_in") this.signedIn(event);
    else if (event.kind === "update") {
      state.update = event.update;
      toast(t("Version {v} of Forge Studio is out", { v: event.update.version }), { action: outside(event.update.page, t("See it"), "button") });
    } else if (event.kind === "cloud") {
      state.cloud = event.cloud;
      if (state.cloud.required && !state.cloud.inside) return location.reload(); // locked out again
      lastTime(this);
      this.drawRail();
    } else if (event.kind === "infinity") {
      state.infinity = event.infinity;
      this.composer.draw();
    } else if (event.kind === "line") {
      state.line = event.line;
      this.composer.queue.draw();
    } else if (event.kind === "limits") state.usage = event.limits;
    else if (event.kind === "roblox") state.roblox = event.roblox;
    else if (event.kind === "blender_setup") state.blender_setup = event.setup;
    else if (event.kind === "achievement") {
      const won = medal({ ...event, reached: true }, 3);
      toast(t("Achievement: {name}", { name: achievementName(event) }), { picture: won, action: h("button", { class: "button", onclick: () => this.go("journey") }, t("Open the journey")) });
      move(won, { transform: "rotateY(900deg) scale(.3)" }, { ms: 1100 });
      sparks(won, { many: 30, force: 1.2 });
    } else if (event.kind === "trouble") toast(t(event.message), { hint: event.hint && t(event.hint), bad: true });
    else if (event.kind === "folders") state.folders = event.folders;
    else if (event.kind === "run") {
      state.run = event.run;
      if (event.run) this.moved = false;
      this.composer.draw();
      this.drawRail();
      this.chat.take(event);
    } else if (event.kind === "conversation") {
      const { id, title, updated_at } = event;
      state.conversations = [{ id, title, updated_at }, ...state.conversations.filter((c) => c.id !== id)];
      this.tabs.draw();
    } else if (event.kind === "conversation_deleted") {
      state.conversations = state.conversations.filter((c) => c.id !== event.id);
      this.tabs.close(event.id);
    } else this.chat.take(event);
    for (const area of Object.values(this.areas)) area.take?.(event);
    this.tour?.take(event);
  }

  /** The first change of a run brings the 3D studio, so that one sees what is being built. */
  sceneChanged(before, after) {
    this.composer.drawUnder();
    const built = after.has_model && after.version > before.version && after.objects.length !== before.objects.length;
    if (this.area === "home" && this.state.run && built && !this.moved) {
      this.moved = true;
      this.go("studio");
    }
  }

  accountsChanged() {
    this.composer.draw();
    if (!this.chat.messages.length && !this.chat.waiting) this.chat.render();
  }

  async signedIn(event) {
    await this.openAccounts();
    this.areas.settings.accounts.signedIn(event);
  }

  get none() {
    return readyOnes(this.state.accounts).length === 0;
  }

  // --- the project ---

  saveProject() {
    return this.attempt(async () => {
      await tool("forge_save_project");
      toast(t("Saved"));
    });
  }

  reveal(path) {
    return this.attempt(() => post("/api/reveal", { path }));
  }
}

document.addEventListener("keydown", (event) => {
  if (!(event.ctrlKey || event.metaKey) || event.altKey || event.shiftKey) return;
  if (event.key === "s") {
    event.preventDefault();
    closeMenu();
    const area = app.areas[app.area];
    if (area?.save) area.save();
    else if (app.state?.stage.project) app.saveProject();
  }
});

const app = new App();
app.start().catch((error) => {
  console.error(error);
  toast(error instanceof Problem ? error.message : "Forge Studio could not open.", { hint: error.hint, bad: true });
});
