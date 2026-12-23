// The tour: an ember shows the app, one area after the other. It can be skipped and seen again.

import { blenderHelp } from "./blender.js";
import { byId, closeMenu, fill, h, icon } from "./dom.js";
import { t } from "./i18n.js";
import { ember, still } from "./sprites.js";

const EDGE = 24; // from the window's edge
const HEAD = 72; // of the ember above the card

const stops = (app) => [
  { title: () => (app.state.cloud?.person ? t("Welcome, {name}!", { name: app.state.cloud.person.name }) : t("Welcome!")),
    text: t("I will show you where everything is. It takes a minute.") },
  { area: "home", at: ".composer .box", title: () => t("Ask for anything"),
    text: t("A model, a sound, a screen for your game. Write it here and the agents make it while you watch.") },
  { area: "settings", part: "accounts", at: ".settings .accounts", title: () => t("Connect an AI"),
    text: t("Claude, ChatGPT or one with a free plan. The agents need one. The workshops also work without.") },
  { area: "studio", at: "#area-studio", title: () => t("Your scene in 3D"),
    text: t("Turn it, move things, change colours and export for Roblox and other engines."),
    more: () => app.state.stage.blender === "missing" && [h("p", {}, t("Forge Studio builds in Blender, which is free, and did not find it here.")), blenderHelp(app)] },
  { area: "sound", at: "#area-sound .maker-side", title: () => t("Make things yourself"),
    text: t("Sounds, sprites, game screens, covers and videos have a workshop each. Choose something, change it, save it to the project.") },
  { area: "room", at: ".room-scene", title: () => t("Watch the agents work"),
    text: t("Who is busy, with what, and how many tokens it took.") },
  { area: "code", at: ".rail [data-area=code]", title: () => t("Your code and your notes"),
    text: t("Open the folder of your game and your Obsidian vault. You decide what the agents may read, and they ask before they change a file.") },
  { area: "journey", at: ".rail [data-area=journey]", title: () => t("Your journey"),
    text: t("Days in a row, time, goals and achievements. A day without tokens left does not break the row.") },
  { area: "settings", part: "look", at: ".themes", title: () => t("Make it yours"),
    text: t("Choose a theme. If this computer is slow, switch on the low-power mode."),
    more: () => h("label", { class: "switch" }, h("input", { type: "checkbox", checked: app.state.preferences.look.lean, onchange: (e) => app.prefer({ look: { ...app.state.preferences.look, lean: e.target.checked } }) }), h("span", {}, t("Low-power mode"))) },
  { area: "home", title: () => t("That was the tour"),
    text: t("You find it again in Settings, under Help and updates. Have fun!") },
];

export class Tour {
  constructor(app) {
    this.app = app;
    this.stops = stops(app);
    this.at = 0;
    this.ember = h("canvas", { class: "guide", "aria-hidden": "true" });
    this.ring = h("div", { class: "tour-ring", hidden: true });
    this.card = h("section", { class: "tour", role: "dialog", "aria-labelledby": "tour-title", "aria-describedby": "tour-text" });
    this.shade = h("div", { class: "tour-shade" });
    document.body.append(this.shade, this.ring, this.card);
    this.keys = (event) => event.key === "Escape" && !event.defaultPrevented && this.end();
    this.sized = () => this.place();
    document.addEventListener("keydown", this.keys);
    addEventListener("resize", this.sized);
    this.clock = setInterval(() => { this.move(); this.place(); }, 260); // areas may still be loading
    closeMenu();
    this.show(0);
  }

  async show(at) {
    this.at = at;
    const { area, part } = this.stops[at];
    this.draw();
    this.card.querySelector(".button.main:last-child")?.focus();
    if (area) await this.app.attempt(() => this.app.go(area, part));
    if (this.at !== at) return;
    this.card.querySelector(".row > .button.main")?.focus({ preventScroll: true });
    this.place();
  }

  draw() {
    const { at } = this;
    const stop = this.stops[at];
    const last = this.stops.length - 1;
    const middle = at === 0 || at === last;
    this.card.classList.toggle("middle", middle);
    this.shade.classList.toggle("on", middle);
    const go = (to) => () => this.show(to);
    fill(this.card, this.ember,
      h("div", { class: "tour-steps", role: "img", "aria-label": t("Step {n} of {m}", { n: at + 1, m: last + 1 }) }, this.stops.map((_, i) => h("i", { class: i <= at && "done" }))),
      h("h2", { id: "tour-title" }, stop.title()), h("p", { id: "tour-text" }, stop.text), stop.more?.() || null,
      h("div", { class: "row" },
        at < last && h("button", { class: "quiet", onclick: () => this.end() }, t("Skip")), h("div", { class: "push" }),
        at > 0 && h("button", { class: "quiet", onclick: go(at - 1) }, t("Back")),
        h("button", { class: "button main", onclick: at < last ? go(at + 1) : () => this.end() }, at === 0 ? t("Show me") : at < last ? t("Next") : t("Start creating"), icon("right"))));
    this.move();
    this.place();
  }

  take(event) {
    if (["blender_setup", "stage"].includes(event.kind) && this.stops[this.at].more) this.draw();
  }

  move() {
    if (document.hidden) return;
    const n = still() ? 0 : (this.beat = (this.beat ?? 0) + 1);
    const size = this.card.classList.contains("middle") ? 6 : 4;
    if (this.ember.width !== 22 * size) Object.assign(this.ember, { width: 22 * size, height: 20 * size });
    const ctx = this.ember.getContext("2d");
    ctx.setTransform(size, 0, 0, size, 0, 0);
    ctx.clearRect(0, 0, 22, 20);
    const proud = this.at === this.stops.length - 1;
    ember(ctx, 0, 3, "forge", { flame: n, mood: proud || n % 30 > 25 ? "happy" : n % 13 === 4 ? "blink" : "idle", tool: n % 14 > 9 && n % 2 ? "down" : "up" });
  }

  /** The ring around what is meant, and the card in a corner that leaves it free. */
  place() {
    const target = this.stops[this.at].at && document.querySelector(this.stops[this.at].at);
    const found = target?.getBoundingClientRect();
    this.ring.hidden = !found?.width;
    if (found?.width) {
      const [x, y] = [Math.max(found.x - 5, 3), Math.max(found.y - 5, 3)];
      Object.assign(this.ring.style, { left: `${x}px`, top: `${y}px`, width: `${Math.min(found.right + 5, innerWidth - 3) - x}px`, height: `${Math.min(found.bottom + 5, innerHeight - 3) - y}px` });
    }
    if (this.card.classList.contains("middle")) return this.card.removeAttribute("style");
    const { offsetWidth: w, offsetHeight: high } = this.card;
    const corners = [[innerWidth - w - EDGE, innerHeight - high - EDGE], [innerWidth - w - EDGE, HEAD + EDGE], [EDGE + 60, HEAD + EDGE]];
    const covered = ([x, y]) => (found ? Math.max(Math.min(x + w, found.right) - Math.max(x, found.x), 0) * Math.max(Math.min(y + high, found.bottom) - Math.max(y - HEAD, found.y), 0) : 0);
    const [x, y] = corners.reduce((best, one) => (covered(one) < covered(best) ? one : best));
    Object.assign(this.card.style, { left: `${x}px`, top: `${y}px` });
    return undefined;
  }

  end() {
    clearInterval(this.clock);
    document.removeEventListener("keydown", this.keys);
    removeEventListener("resize", this.sized);
    for (const el of [this.card, this.ring, this.shade]) el.remove();
    this.app.tour = null;
    if (!this.app.state.preferences.toured) this.app.prefer({ toured: true });
    byId("write")?.focus();
  }
}
