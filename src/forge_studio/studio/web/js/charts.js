// Charts that more than one area shows.

import { h } from "./dom.js";
import { language, number, short, t } from "./i18n.js";

/** The name of a day as the server writes it, `days` after `from`. */
export function dayAfter(from, days) {
  const day = new Date(`${from}T12:00Z`);
  day.setUTCDate(day.getUTCDate() + days);
  return day.toISOString().slice(0, 10);
}

export const sayDay = (name, how = { weekday: "long", day: "numeric", month: "long" }) => new Date(`${name}T12:00Z`).toLocaleDateString(language, { timeZone: "UTC", ...how });

const SVG = "http://www.w3.org/2000/svg";
function make(tag, props, text) {
  const el = document.createElementNS(SVG, tag);
  for (const [k, v] of Object.entries(props)) el.setAttribute(k, v);
  if (text) el.textContent = text;
  return el;
}

/** Two weeks as bars, one colour: the tokens of each day. Nothing when there were none. */
export function tokenBars(today, tokensOf) {
  const days = [...Array(14).keys()].map((n) => dayAfter(today, n - 13)).map((day) => ({ day, all: tokensOf(day) }));
  const most = Math.max(...days.map((d) => d.all));
  if (!most) return null;
  const chart = make("svg", { viewBox: "0 0 560 120", class: "bars", role: "img", "aria-label": t("Tokens of the last 14 days, at most {n} in one day", { n: number(most) }) });
  days.forEach(({ day, all }, i) => {
    const high = all ? Math.max((all / most) * 76, 2) : 0;
    const top = 100 - high;
    const round = Math.min(4, high);
    const group = make("g", {});
    group.append(make("title", {}, `${sayDay(day)}: ${number(all)}`), make("rect", { x: i * 40, y: 0, width: 40, height: 120, fill: "transparent" }));
    if (high) group.append(make("path", { class: "bar", d: `M${i * 40 + 8} 100V${top + round}q0 ${-round} ${round} ${-round}h${24 - 2 * round}q${round} 0 ${round} ${round}V100z` }));
    group.append(make("text", { x: i * 40 + 20, y: 115, "text-anchor": "middle" }, String(Number(day.slice(8)))));
    if (all === most) group.append(make("text", { x: i * 40 + 20, y: 94 - high, "text-anchor": "middle", class: "value" }, short(all)));
    chart.append(group);
  });
  return h("figure", {}, h("figcaption", { class: "dim" }, t("Tokens of the last 14 days")), chart);
}
