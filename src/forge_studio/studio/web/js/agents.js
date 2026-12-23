// Who can answer: Claude, ChatGPT, and the other providers that the user connected.

import { language, t } from "./i18n.js";

export const VENDORS = { claude: "Claude", chatgpt: "ChatGPT" };
const names = { ...VENDORS };

export function learn(accounts) {
  for (const provider of accounts.providers) names[provider.id] = provider.name;
}

export const nameOf = (agent) => names[agent] ?? agent;
export const tint = (agent) => (agent in VENDORS || agent === "team" || agent === "both" ? agent : "other");

export function isReady(accounts, agent) {
  return agent in VENDORS ? accounts[agent].ready : accounts.providers.some((p) => p.id === agent && p.ready);
}

export const readyOnes = (accounts) => [...Object.keys(VENDORS), ...accounts.providers.map((p) => p.id)].filter((a) => isReady(accounts, a));

/** Who takes part when a message goes to `to`. */
export function members(to, { team }) {
  if (to === "both") return Object.keys(VENDORS);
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
