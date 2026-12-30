// Who can answer: Claude, ChatGPT, and the other providers that the user connected.

import { language, t } from "./i18n.js";

export const VENDORS = { claude: "Claude", chatgpt: "ChatGPT" };
const names = { ...VENDORS, infinity: "ForgeInfinity" };

export function learn(accounts) {
  for (const provider of accounts.providers) names[provider.id] = provider.name;
}

export const nameOf = (agent) => (agent === "own" ? t("Another server") : names[agent] ?? agent);
export const tint = (agent) => (agent in VENDORS || ["team", "both", "duel", "infinity"].includes(agent) ? agent : "other");

export function isReady(accounts, agent) {
  return agent in VENDORS ? accounts[agent].ready : accounts.providers.some((p) => p.id === agent && p.ready);
}

export const MOST_RIVALS = 4;

/** Who fights a duel: those the user chose and that can answer now, or the first two that can. */
export function rivals({ accounts, preferences }) {
  const ready = readyOnes(accounts);
  const chosen = preferences.duel.rivals.filter((a) => ready.includes(a));
  return chosen.length > 1 ? chosen : [...new Set([...chosen, ...ready])].slice(0, 2);
}

export const readyOnes = (accounts) => [...Object.keys(VENDORS), ...accounts.providers.map((p) => p.id)].filter((a) => isReady(accounts, a));

/** Whether a service of ForgeInfinity has run out and is left alone for a while. */
export const resting = (link) => Boolean(link.until) && link.until * 1000 > Date.now();

/** Who answers in ForgeInfinity: the first in the order that is on and has not run out. */
export const answersNow = (infinity) => infinity.links.find((link) => link.on && !resting(link))?.agent ?? null;

/** Who takes part when a message goes to `to`. */
export function members(to, { preferences: { team, duel }, infinity }) {
  if (to === "infinity") return [answersNow(infinity)].filter(Boolean);
  if (to === "both") return Object.keys(VENDORS);
  if (to === "duel") return duel.rivals;
  if (to === "team") return [...new Set([team.planner, team.builder, team.reviewer].filter(Boolean))];
  return [to];
}

export function teamInWords({ planner, builder, reviewer }) {
  const say = { planner: t("{name} plans"), builder: t("{name} builds"), reviewer: t("{name} reviews") };
  const parts = Object.entries({ planner, builder, reviewer }).filter(([, who]) => who)
    .map(([role, who]) => say[role].replace("{name}", nameOf(who)));
  return `${new Intl.ListFormat(language, { type: "conjunction" }).format(parts)}.`;
}

/** Whether each request costs money, apart from a plan. */
export function billed(accounts, agent) {
  if (agent in VENDORS) return accounts[agent].via === "key";
  return accounts.providers.find((p) => p.id === agent)?.kind === "paid";
}
