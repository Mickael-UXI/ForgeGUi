// The journey: the streak and its fire, the calendar, time, tokens, goals and achievements.

import { nameOf } from "../agents.js";
import { get } from "../api.js";
import { dayAfter, sayDay, tokenBars } from "../charts.js";
import { fill, h } from "../dom.js";
import { number, short, t } from "../i18n.js";
import { achievementName, medal } from "../medals.js";
import { BLOW, count, deal, move } from "../motion.js";
import { portrait, still } from "../sprites.js";

const TILE = 8;
const ROWS = 15;
const WEEKS = 53;
const CELL = 17; // a day of the calendar with its gap
const FIRES = { // from the tips to the coals, on dark and on light ground
  hot: [["#5a2116", "#b3482a", "#f0953f", "#ffe3a0"], ["#ffe0bd", "#fbb76c", "#ee8338", "#c94f1f"]],
  cold: [["#1d3a5c", "#3f78b4", "#86b0e6", "#dcecff"], ["#d9e8fb", "#9cc2ee", "#5a92d2", "#2f649f"]],
};
const LEVELS = [15, 45, 120]; // minutes in use; an active day has 1 to 4 steps of heat

export function duration(seconds) {
  const minutes = Math.floor(seconds / 60);
  if (minutes < 60) return t("{n} min", { n: minutes });
  return t("{h} h {m} min", { h: number(Math.floor(minutes / 60)), m: String(minutes % 60).padStart(2, "0") });
}

/** A fire of tiles. The longer the streak, the higher it burns; on a frozen day it is blue. */
class Fire {
  constructor() {
    this.canvas = h("canvas", { class: "fire", "aria-hidden": "true" });
    this.heat = [];
    this.strength = 0;
    new ResizeObserver(() => this.size()).observe(this.canvas);
    addEventListener("theme", () => this.draw());
  }

  size() {
    const wide = Math.ceil(this.canvas.clientWidth / TILE);
    if (!wide || wide === this.wide) return;
    this.wide = wide;
    this.canvas.width = wide * TILE;
    this.canvas.height = ROWS * TILE;
    this.heat = new Float32Array(wide * ROWS);
    this.warm();
  }

  set(strength, cold) {
    [this.strength, this.cold] = [strength, cold];
    this.warm();
  }

  warm() {
    for (let i = 0; i < 40 && this.wide; i += 1) this.step();
    this.draw();
  }

  step() {
    const { heat, wide } = this;
    const at = (ROWS - 1) * wide;
    for (let x = 0; x < wide; x += 1) heat[at + x] = this.strength * (0.55 + 0.45 * Math.random());
    const loss = 0.2 - 0.11 * this.strength;
    for (let y = 0; y < ROWS - 1; y += 1) {
      for (let x = 0; x < wide; x += 1) {
        const from = Math.min(Math.max(x + Math.floor(Math.random() * 3) - 1, 0), wide - 1);
        heat[y * wide + x] = Math.max(heat[(y + 1) * wide + from] - Math.random() * loss, 0);
      }
    }
  }

  draw() {
    if (!this.wide) return;
    const ctx = this.canvas.getContext("2d");
    const light = "light" in document.documentElement.dataset;
    const steps = FIRES[this.cold ? "cold" : "hot"][light ? 1 : 0];
    ctx.clearRect(0, 0, this.canvas.width, this.canvas.height);
    this.heat.forEach((heat, i) => {
      if (heat < 0.12) return;
      ctx.fillStyle = steps[Math.min(Math.floor(heat * 4.4), 3)];
      ctx.fillRect((i % this.wide) * TILE, Math.floor(i / this.wide) * TILE, TILE - 1, TILE - 1);
    });
  }

  run() {
    clearInterval(this.timer);
    this.timer = setInterval(() => {
      if (document.hidden || still() || !this.wide) return;
      this.step();
      this.draw();
    }, 90);
  }

  rest() {
    clearInterval(this.timer);
  }
}

export class Area {
  constructor(app, root) {
    this.app = app;
    root.className = "journey";
    this.fire = new Fire();
    this.weeks = 0;
    root.append(
      h("div", { class: "journey-in" },
        h("section", { class: "hearth", "aria-labelledby": "streak" }, this.fire.canvas, this.streak = h("div", { class: "streak" }), this.goals = h("div", { class: "goals" })),
        this.calendar = h("section", { class: "calendar", "aria-label": t("Active days") }),
        this.use = h("section", { class: "use" }),
        this.duels = h("section", { class: "duels", "aria-labelledby": "duels", hidden: true }),
        this.medals = h("section", {}),
        this.own = h("section", {})));
    new ResizeObserver(() => this.found && this.fits() !== this.weeks && this.drawCalendar()).observe(this.calendar);
    addEventListener("theme", () => this.found && this.drawMedals());
  }

  async show() {
    this.fire.run();
    await this.load();
    if (this.found) this.unfold();
  }

  /** The numbers run up, the calendar lights up week by week, the bars grow and the medals turn. */
  unfold() {
    const streak = this.streak.querySelector("b");
    count(this.found.streak, (n) => { streak.textContent = number(Math.round(n)); });
    for (const meter of this.goals.querySelectorAll("meter")) count(meter.value, (n) => { meter.value = n; });
    this.grid.querySelectorAll(".day:not(.after)").forEach((day, i) => move(day, { opacity: 0, transform: "scale(.2)" }, { ms: 260, ease: BLOW, wait: Math.floor(i / 7) * 11 + (i % 7) * 14 }));
    this.use.querySelectorAll(".bar").forEach((bar, i) => move(bar, { transform: "scaleY(0)" }, { ms: 420, wait: 120 + i * 24 }));
    deal(this.medals.querySelectorAll("li"));
    this.medals.querySelectorAll("li.got canvas").forEach((one, i) => move(one, { transform: "rotateY(540deg)" }, { ms: 900, wait: 160 + i * 70 }));
  }

  hide() {
    this.fire.rest();
  }

  take(event) {
    if (event.kind === "journey" || event.kind === "limits") this.later();
    if (event.kind === "preferences" && JSON.stringify(event.preferences.journey) !== this.wanted) this.later();
  }

  later() {
    if (this.app.area !== "journey") return;
    clearTimeout(this.wait);
    this.wait = setTimeout(() => this.load(), 400);
  }

  tick(time) {
    if (this.app.area !== "journey" || !this.found) return;
    this.time = time;
    this.drawTimes();
    if (this.minutes !== Math.floor(time.today / 60)) this.later();
  }

  async load() {
    this.found = (await this.app.attempt(() => get("/api/journey"))) ?? this.found;
    if (!this.found) return;
    this.wanted = JSON.stringify(this.app.state.preferences.journey);
    this.days = new Map(this.found.days.map((d) => [d.date, d]));
    const now = this.day(this.found.today);
    this.time = { session: this.found.session, today: now.seconds, total: this.found.total };
    this.minutes = Math.floor(now.seconds / 60);
    this.drawStreak(now);
    this.drawCalendar();
    this.drawUse();
    this.drawDuels();
    this.drawMedals();
    this.drawOwn();
  }

  day(name) {
    return this.days.get(name) ?? { date: name, seconds: 0, tokens: 0, answers: 0, state: name >= this.found.today ? "open" : "missed" };
  }

  // --- the streak and the goals ---

  drawStreak(now) {
    const { streak, longest, week } = this.found;
    const { minutes, days } = this.app.state.preferences.journey;
    const cold = now.state === "frozen";
    const about = cold ? t("A limit ended today, so the day is frozen: it does not count and does not break your streak.")
      : now.state === "active" ? t("Today counts.")
        : streak ? t("Today counts with one answer of an agent or 5 minutes of use.") : t("One answer of an agent or 5 minutes of use begins a streak.");
    fill(this.streak,
      h("h1", { id: "streak" }, h("b", {}, number(streak)), " ", streak === 1 ? t("day in a row") : t("days in a row")),
      h("p", {}, about),
      longest > streak && h("p", { class: "dim" }, t("Your longest streak: {n} days", { n: number(longest) })));
    const part = (name, value, most, says) => h("div", {}, h("span", {}, name), h("b", {}, says), h("meter", { min: 0, max: most, value: Math.min(value, most), "aria-label": name }));
    fill(this.goals,
      part(t("Goal of today"), this.minutes, minutes, t("{n} of {m} min", { n: number(this.minutes), m: number(minutes) })),
      part(t("Goal of the week"), week, days, t("{n} of {m} days", { n: week, m: days })));
    this.fire.set(streak || now.state === "active" ? 0.62 + 0.38 * Math.min(streak / 30, 1) : cold ? 0.5 : 0.26, cold);
  }

  // --- the calendar ---

  fits() {
    return Math.min(Math.max(Math.floor((this.calendar.clientWidth - 34) / CELL), 12), WEEKS);
  }

  drawCalendar() {
    const { today } = this.found;
    this.weeks = this.fits();
    const weekday = (new Date(`${today}T12:00Z`).getUTCDay() + 6) % 7; // Monday is 0
    const first = dayAfter(today, -weekday - 7 * (this.weeks - 1));
    this.now ??= today;
    const cells = [...Array(this.weeks * 7).keys()].map((n) => dayAfter(first, n));
    const months = cells.filter((_, n) => n % 7 === 0).map((name, column) => ({ name, column }))
      .filter(({ name, column }, i, all) => column < this.weeks - 1 && name.slice(0, 7) !== all[i - 1]?.name.slice(0, 7) && (column > 0 || name.slice(8) < "15"));
    const active = cells.filter((name) => this.day(name).state === "active").length;
    this.grid = h("div", { class: "days", role: "group", tabindex: "0", "aria-label": t("{n} active days in {m} weeks. The arrow keys move through the days.", { n: active, m: this.weeks }),
      onkeydown: (event) => this.move(event, cells), onpointerover: (e) => e.target.dataset?.day && this.point(e.target.dataset.day) },
    cells.map((name) => {
      const { state, seconds } = this.day(name);
      const heat = state === "active" ? ` h${1 + LEVELS.filter((m) => seconds >= m * 60).length}` : "";
      return h("i", { class: `day ${name > today ? "after" : state}${heat}${name === today ? " today" : ""}`, "data-day": name });
    }));
    const line = h("div", { class: "months", "aria-hidden": "true" }, months.map(({ name, column }) => {
      const label = h("span", {}, sayDay(name, { month: "short" }));
      label.style.gridColumn = `${column + 1} / span 3`;
      return label;
    }));
    this.about = h("p", { class: "about-day", "aria-live": "polite" });
    fill(this.calendar,
      h("header", {}, h("h2", {}, t("Active days")), h("div", { class: "legend" }, h("span", {}, t("Less time")), [1, 2, 3, 4].map((n) => h("i", { class: `day active h${n}` })), h("span", {}, t("more")), h("i", { class: "day frozen" }), h("span", {}, t("Frozen by a limit")))),
      h("div", { class: "year" }, h("div", { class: "weekdays", "aria-hidden": "true" }, [0, 2, 4].map((n) => h("span", {}, sayDay(dayAfter(first, n), { weekday: "short" })))), h("div", {}, line, this.grid)),
      this.about,
      h("details", {}, h("summary", {}, t("Days as a table")), h("table", { class: "table" }, h("thead", {}, h("tr", {}, [t("Day"), t("Time in use"), t("Answers"), t("Tokens")].map((x) => h("th", {}, x)))),
        h("tbody", {}, this.found.days.filter((d) => d.state === "active" || d.state === "frozen").reverse().slice(0, 60).map((d) => h("tr", {}, h("td", {}, sayDay(d.date), d.state === "frozen" && h("small", {}, ` ${t("Frozen")}`)), h("td", {}, duration(d.seconds)), h("td", {}, number(d.answers)), h("td", {}, number(d.tokens))))))));
    this.point(cells.includes(this.now) ? this.now : today);
  }

  move(event, cells) {
    const by = { ArrowLeft: -7, ArrowRight: 7, ArrowUp: -1, ArrowDown: 1 }[event.key];
    if (!by) return;
    event.preventDefault();
    const next = cells[cells.indexOf(this.now) + by];
    if (next && next <= this.found.today) this.point(next);
  }

  point(name) {
    if (name > this.found.today) return;
    this.now = name;
    this.grid.querySelector(".now")?.classList.remove("now");
    this.grid.querySelector(`[data-day="${name}"]`)?.classList.add("now");
    const day = this.day(name);
    const says = day.state === "frozen" ? t("Frozen: a limit had ended.") : day.state === "active" ? null : name === this.found.today ? t("Not counted yet.") : t("No activity.");
    const parts = day.seconds >= 60 || day.answers ? [duration(day.seconds), day.answers === 1 ? t("1 answer") : t("{n} answers", { n: number(day.answers) }), t("{n} tokens", { n: short(day.tokens) })].join(", ") : null;
    fill(this.about, h("b", {}, sayDay(name)), " ", [says, parts].filter(Boolean).join(" "));
  }

  // --- the duels ---

  drawDuels() {
    const all = Object.entries(this.found.duels).sort(([, a], [, b]) => b - a);
    this.duels.hidden = !all.length;
    const most = all[0]?.[1];
    fill(this.duels, h("h2", { id: "duels" }, t("Duels won")), h("ol", {}, all.map(([agent, wins]) => h("li", {}, portrait(agent), h("b", {}, nameOf(agent)),
      h("meter", { min: 0, max: most, value: wins, "aria-label": nameOf(agent) }), h("span", { class: "size" }, number(wins))))));
  }

  // --- time and tokens ---

  drawUse() {
    const { tokens, today } = this.found;
    const list = (title, rows) => h("dl", {}, h("h2", {}, title), rows.map(([name, value]) => h("div", {}, h("dt", {}, name), h("dd", {}, value))));
    this.times = [h("span"), h("span"), h("span")];
    fill(this.use,
      list(t("Time in use"), [[t("This session"), this.times[0]], [t("Today"), this.times[1]], [t("Since the beginning"), this.times[2]]]),
      list(t("Tokens"), [[t("Today"), short(tokens.today)], [t("This month"), short(tokens.month)], [t("Since the beginning"), short(tokens.ever)]].map(([name, value]) => [name, value])),
      tokenBars(today, (day) => this.day(day).tokens) ?? h("p", { class: "dim" }, t("The tokens of each day appear here after the first answer.")),
      h("p", { class: "dim small" }, t("Time counts while this window is visible and you touched it in the last two minutes. Everything here stays on this computer.")));
    this.drawTimes();
  }

  drawTimes() {
    [this.time.session, this.time.today, this.time.total].forEach((value, i) => { this.times[i].textContent = duration(value); });
  }

  // --- achievements ---

  drawMedals() {
    const all = [...this.found.achievements].sort((a, b) => Boolean(b.reached) - Boolean(a.reached));
    const reached = all.filter((a) => a.reached).length;
    const left = (a) => (a.of === "seconds" ? `${duration(a.value)} / ${t("{h} h", { h: a.target / 3600 })}` : `${short(a.value)} / ${short(a.target)}`);
    fill(this.medals,
      h("h2", {}, t("Achievements"), " ", h("small", {}, t("{n} of {m}", { n: reached, m: all.length }))),
      h("ul", { class: "medals" }, all.map((a) => h("li", { class: a.reached ? "got" : "" }, medal(a), h("div", {}, h("b", {}, achievementName(a)),
        a.reached ? h("small", {}, sayDay(a.reached, { day: "numeric", month: "long", year: "numeric" })) : h("small", {}, left(a)), !a.reached && h("meter", { min: 0, max: a.target, value: a.value, "aria-label": achievementName(a) }))))));
  }

  // --- what the user sets ---

  drawOwn() {
    if (this.own.contains(document.activeElement)) return;
    const { journey } = this.app.state.preferences;
    const change = (part) => this.app.prefer({ journey: { ...this.app.state.preferences.journey, ...part } });
    const goal = (name, title, min, max) => h("label", { class: "field" }, h("span", {}, title), h("input", { type: "number", id: `goal-${name}`, min, max, value: journey[name],
      onchange: (e) => (e.target.checkValidity() ? change({ [name]: Number(e.target.value) }) : e.target.reportValidity()) }));
    const here = Intl.DateTimeFormat().resolvedOptions().timeZone;
    fill(this.own,
      h("h2", {}, t("Goals and time zone")),
      h("div", { class: "three" }, goal("minutes", t("Minutes a day"), 5, 600), goal("days", t("Active days a week"), 1, 7),
        h("label", { class: "field" }, h("span", {}, t("Time zone")), h("select", { id: "zone", onchange: (e) => change({ zone: e.target.value }) },
          h("option", { value: "auto", selected: journey.zone === "auto" }, t("This computer’s ({zone})", { zone: here })), Intl.supportedValuesOf("timeZone").map((zone) => h("option", { value: zone, selected: journey.zone === zone }, zone.replaceAll("_", " ")))))),
      h("p", { class: "dim small" }, t("A day begins and ends at midnight in this time zone.")));
  }
}
