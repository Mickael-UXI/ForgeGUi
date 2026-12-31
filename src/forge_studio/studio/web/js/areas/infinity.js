// ForgeInfinity: the loop of services that take over from each other, and their order.

import { VENDORS, answersNow, nameOf, resting } from "../agents.js";
import { post } from "../api.js";
import { fill, h, icon } from "../dom.js";
import { moment } from "../goods.js";
import { closed, language, short, t } from "../i18n.js";
import { BLOW, slide } from "../motion.js";
import { portrait } from "../sprites.js";

const SVG = "http://www.w3.org/2000/svg";
const [WIDE, HIGH, PAD, FALL] = [800, 250, 90, 62]; // of the loop's drawing
const MOST_ON_LOOP = 8;
const TURN = Math.PI * 2;
const POINTS = 96;
const SHIFTS = 24;

const at = (angle) => [WIDE / 2 + (WIDE / 2 - PAD) * Math.cos(angle), HIGH / 2 - 14 + FALL * 1.35 * Math.sin(angle * 2)];

const line = (from, to) => Array.from({ length: POINTS + 1 }, (_, i) => at(from + ((to - from) * i) / POINTS)
  .map((v) => v.toFixed(1)).join(" ")).map((point, i) => `${i ? "L" : "M"}${point}`).join("");

/** Where `n` of them sit, so that nobody sits on somebody where the loop crosses itself. */
function places(n) {
  const angles = (shift) => Array.from({ length: n }, (_, i) => TURN * ((i + shift) / n));
  const room = (all) => Math.min(...all.flatMap((a, i) => all.slice(i + 1).map((b) => Math.hypot(at(a)[0] - at(b)[0], at(a)[1] - at(b)[1]))), WIDE);
  const tried = Array.from({ length: SHIFTS }, (_, i) => angles(i / SHIFTS - 0.5));
  return tried.reduce((best, now) => (room(now) > room(best) + 1 ? now : best));
}

const clock = (seconds) => {
  const when = new Date(seconds * 1000);
  return when.toLocaleString(language, when - Date.now() < 72e6 ? { hour: "2-digit", minute: "2-digit" } : { weekday: "short", hour: "2-digit", minute: "2-digit" });
};

export class Area {
  constructor(app, root) {
    this.app = app;
    root.className = "infinity";
    root.append(this.page = h("div", { class: "infinity-in" }));
    // Drawn after the click that this release makes: drawn at once, it would replace the button under it.
    const letGo = () => {
      if (!this.pressed) return;
      this.pressed = false;
      if (this.late) setTimeout(() => this.draw());
    };
    addEventListener("pointerup", letGo);
    addEventListener("pointercancel", letGo);
  }

  show() {
    this.shown = true;
    this.draw();
  }

  hide() {
    this.shown = false;
    this.pressed = false;
    clearTimeout(this.timer);
  }

  take(event) {
    if (this.shown && ["infinity", "accounts", "preferences", "run", "limits"].includes(event.kind)) this.draw();
  }

  get links() {
    return this.app.state.infinity.links;
  }

  /** Never under the hand: a list that is built again drops the row that is pressed or dragged. */
  draw() {
    this.late = Boolean(this.pressed || this.dragged);
    if (this.late) return;
    const { infinity } = this.app.state;
    const { links } = this;
    const held = this.page.contains(document.activeElement) ? document.activeElement : null;
    const now = answersNow(infinity);
    const on = links.filter((l) => l.on);
    const next = on.find((l) => l.agent !== now && !resting(l));
    const back = Math.min(...on.filter(resting).map((l) => l.until));
    const say = !links.length ? t("Connect the services that you have an account with. They take turns here.")
      : !on.length ? t("Switch on at least one service below.")
        : !now ? t("All of them have run out. The first one is back at {when}.", { when: clock(back) })
          : next ? t("{a} answers now. When it runs out, {b} goes on.", { a: nameOf(now), b: nameOf(next.agent) })
            : t("{a} answers now. Nobody else could go on: connect another service, or switch one on.", { a: nameOf(now) });
    const were = this.standing();
    fill(this.page,
      h("header", {}, h("div", {}, h("h1", {}, "ForgeInfinity"), h("p", {}, t("When one service runs out in the middle of the work, the next one goes on. It knows what was said and built."))),
        now && h("button", { class: "button main", onclick: () => { this.app.go("home"); this.app.composer.choose("infinity"); } }, t("Talk here"))),
      this.loop(on, now, next?.agent),
      h("p", { class: "infinity-now", role: "status" }, say),
      links.length > 0 && h("section", {}, h("h2", {}, t("Who comes after whom")), this.list(now)),
      h("div", { class: "row" }, h("button", { class: links.length ? "button" : "button main", onclick: () => this.app.openAccounts("providers") }, icon("plus"), t("Connect a service")),
        Object.keys(VENDORS).some((a) => !links.some((l) => l.agent === a)) && h("button", { class: "button", onclick: () => this.app.openAccounts() }, t("Connect Claude or ChatGPT"))),
      h("p", { class: "dim" }, t("It is one account of your own for each service. Several accounts of the same service, to get around its limits, break its rules and can cost you the accounts.")),
      infinity.moves.length > 0 && h("section", {}, h("h2", {}, t("Last changes")), h("ul", { class: "moves" }, infinity.moves.slice(-8).reverse().map((m) => h("li", {},
        h("time", {}, moment(m.at * 1000)), h("span", {}, t("{a} stopped and {b} went on.", { a: nameOf(m.from), b: nameOf(m.to) }), m.why && h("small", {}, closed(t(m.why)))))))));
    if (held?.dataset.go) { // the same button of the same service, wherever it is now
      const agent = held.closest("[data-link]").dataset.link;
      const all = [...this.page.querySelectorAll(`[data-link="${CSS.escape(agent)}"] [data-go]`)].filter((b) => !b.disabled);
      (all.find((b) => b.dataset.go === held.dataset.go) ?? all.at(-1))?.focus();
    }
    if (were.size) for (const [who, [el]] of this.standing()) slide(el, were.get(who)?.[1], { ms: 320, ease: BLOW }); // to their new places
    clearTimeout(this.timer); // when somebody has rested enough, nobody sends news of it
    if (Number.isFinite(back)) this.timer = setTimeout(() => this.draw(), Math.min(Math.max(back * 1000 - Date.now() + 500, 500), 3.6e6));
  }

  /** The services on the loop and in the list, and where they are now. */
  standing() {
    const all = this.shown ? this.page.querySelectorAll("[data-link], [data-bead]") : [];
    return new Map([...all].map((el) => [el.dataset.link ? `row ${el.dataset.link}` : `bead ${el.dataset.bead}`, [el, el.getBoundingClientRect()]]));
  }

  // --- the loop ---

  loop(on, now, next) {
    const svg = document.createElementNS(SVG, "svg");
    svg.setAttribute("viewBox", `0 0 ${WIDE} ${HIGH}`);
    svg.setAttribute("aria-hidden", "true");
    const path = (d, name) => {
      const el = document.createElementNS(SVG, "path");
      el.setAttribute("d", d);
      el.setAttribute("class", name);
      el.setAttribute("pathLength", "100");
      svg.append(el);
    };
    const whole = line(0, TURN);
    path(whole, "steel");
    path(whole, "bore");
    const sitting = on.slice(0, MOST_ON_LOOP);
    const angles = places(Math.max(sitting.length, 1));
    const working = this.app.state.run?.to === "infinity";
    if (working) path(whole, "heat flows");
    else if (now && next) { // from the one who answers to the one who would go on
      const [from, to] = [now, next].map((a) => sitting.findIndex((l) => l.agent === a));
      if (from >= 0 && to >= 0) path(line(angles[from], angles[to] + (to < from ? TURN : 0)), "heat");
    }
    const beads = sitting.map((link, i) => {
      const [x, y] = at(angles[i]);
      const bead = h("li", { "data-bead": link.agent, class: link.agent === now ? "now" : resting(link) ? "cold" : "" }, portrait(link.agent, 3), h("b", {}, nameOf(link.agent)),
        resting(link) && h("small", {}, t("back at {when}", { when: clock(link.until) })));
      bead.style.left = `${(x / WIDE) * 100}%`;
      bead.style.top = `${(y / HIGH) * 100}%`;
      return bead;
    });
    return h("div", { class: "loop" }, svg, h("ul", {}, beads));
  }

  // --- the order ---

  list(now) {
    const { usage, preferences } = this.app.state;
    const today = usage.days[usage.today] ?? {};
    return h("ol", { class: "links" }, this.links.map((link, i) => {
      const { agent } = link;
      const used = (today[agent]?.input_tokens ?? 0) + (today[agent]?.output_tokens ?? 0);
      const model = agent in VENDORS ? preferences[agent].model ?? t("The account’s default") : preferences.providers[agent]?.model;
      const state = !link.on ? [link.costs ? t("Each answer can cost money. Switch it on if you want it here.") : t("Switched off")]
        : resting(link) ? [`${closed(t(link.why))} ${t("It is tried again at {when}.", { when: clock(link.until) })}`, "bad"]
          : agent === now ? [t("Answers now"), "good"] : [t("Ready to go on")];
      const step = (way, name, picture, title) => h("button", { class: "quiet small-square", "data-go": name, title, "aria-label": `${title}: ${nameOf(agent)}`, disabled: !this.links[i + way],
        onclick: () => this.move(agent, i + way) }, icon(picture));
      const row = h("li", { draggable: "true", "data-link": agent, class: agent === now ? "now" : resting(link) || !link.on ? "cold" : "",
        onpointerdown: (e) => { if (e.button === 0) this.pressed = true; },
        ondragstart: (e) => { this.dragged = agent; e.dataTransfer.effectAllowed = "move"; e.dataTransfer.setData("text/plain", nameOf(agent)); row.classList.add("held"); },
        ondragover: (e) => { if (!this.dragged) return; e.preventDefault(); this.pass(row, e.clientY); },
        ondrop: (e) => e.preventDefault(),
        ondragend: () => { const { dragged } = this; this.dragged = null; this.move(dragged, [...row.parentElement.children].indexOf(row)); } },
      h("span", { class: "grip", "aria-hidden": "true" }, icon("grip")), portrait(agent), h("div", {}, h("b", {}, nameOf(agent)), model && h("span", { class: "dim" }, ` ${model.split("/").at(-1)}`),
        h("small", { class: state[1] }, state[0]), link.on && resting(link) && h("button", { class: "link", onclick: () => this.app.attempt(() => post(`/api/infinity/${agent}/wake`)) }, t("Try it now"))),
      h("span", { class: "used" }, used ? t("{n} tokens today", { n: short(used) }) : ""),
      h("label", { class: "switch only", title: t("Takes part") }, h("input", { type: "checkbox", checked: link.on, "data-go": "use", "aria-label": t("{name} takes part", { name: nameOf(agent) }), onchange: (e) => this.save({ use: { ...preferences.infinity.use, [agent]: e.target.checked } }) })),
      h("div", { class: "steps-of" }, step(-1, "up", "up", t("Earlier")), step(1, "down", "down", t("Later"))));
      return row;
    }));
  }

  /** While a row is held, the others make room for it. */
  pass(row, y) {
    const held = row.parentElement.querySelector(".held");
    if (!held || held === row) return;
    const { top, height } = row.getBoundingClientRect();
    row[y < top + height / 2 ? "before" : "after"](held);
  }

  move(agent, to) {
    const order = this.links.map((l) => l.agent).filter((a) => a !== agent);
    order.splice(to, 0, agent);
    const { infinity } = this.app.state.preferences;
    if (order.every((a, i) => a === this.links[i].agent)) return this.draw();
    return this.save({ order: [...order, ...infinity.order.filter((a) => !order.includes(a))] });
  }

  save(change) {
    return this.app.prefer({ infinity: { ...this.app.state.preferences.infinity, ...change } });
  }
}
