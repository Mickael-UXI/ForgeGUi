// The small part of Markdown that agents use in answers, built from DOM nodes only.

import { h } from "./dom.js";

const INLINE = /(`[^`\n]+`)|(\*\*[^*\n]+\*\*)|(\*[^*\s][^*\n]*\*)|\[([^\]\n]+)\]\((https:\/\/[^\s)]+)\)/g;

function inline(text) {
  const out = [];
  let last = 0;
  for (const m of text.matchAll(INLINE)) {
    out.push(text.slice(last, m.index));
    if (m[1]) out.push(h("code", {}, m[1].slice(1, -1)));
    else if (m[2]) out.push(h("strong", {}, inline(m[2].slice(2, -2))));
    else if (m[3]) out.push(h("em", {}, m[3].slice(1, -1)));
    // The address stays visible: a model wrote it, so the person decides with open eyes.
    else out.push(h("a", { href: m[5], target: "_blank", rel: "noreferrer noopener" }, m[4]), ` (${new URL(m[5]).host})`);
    last = m.index + m[0].length;
  }
  out.push(text.slice(last));
  return out;
}

const BULLET = /^\s{0,3}[-*+]\s+/;
const NUMBER = /^\s{0,3}\d+[.)]\s+/;
const HEADING = /^#{1,6}\s+/;
const RULE = /^\s{0,3}([-*_])(\s*\1){2,}\s*$/;
const isTable = (line, next) => line.includes("|") && /^\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?\s*$/.test(next ?? "") && next.includes("-");
const cells = (line) => line.trim().replace(/^\||\|$/g, "").split(/(?<!\\)\|/).map((c) => inline(c.trim().replaceAll("\\|", "|")));

export function markdown(text) {
  const out = [];
  const lines = text.split("\n");
  let i = 0;
  const run = (test) => {
    const from = i;
    while (i < lines.length && test(lines[i], lines[i + 1])) i++;
    return lines.slice(from, i);
  };
  /** The items of a list. Lines that are set in belong to the item before them. */
  const items = (mark) => {
    const list = [];
    while (i < lines.length && mark.test(lines[i])) {
      const first = lines[i++].replace(mark, "");
      const more = run((l, next) => /^\s{2,}\S/.test(l) || (!l.trim() && /^\s{2,}\S/.test(next ?? "")));
      const deep = Math.min(...more.filter((l) => l.trim()).map((l) => l.search(/\S/)));
      const inside = more.length ? markdown([first, ...more.map((l) => l.slice(deep))].join("\n")) : [];
      list.push(h("li", {}, inside.length ? inside.map((el, at) => (at === 0 && el.tagName === "P" ? [...el.childNodes] : el)) : inline(first)));
      if (!lines[i]?.trim() && mark.test(lines[i + 1] ?? "")) i++;
    }
    return list;
  };
  while (i < lines.length) {
    const line = lines[i];
    if (!line.trim()) i++;
    else if (line.startsWith("```")) {
      i++;
      const code = run((l) => !l.startsWith("```"));
      i++;
      out.push(h("pre", {}, h("code", {}, code.join("\n"))));
    } else if (HEADING.test(line)) {
      out.push(h("h3", {}, inline(line.replace(HEADING, ""))));
      i++;
    } else if (RULE.test(line)) {
      out.push(h("hr"));
      i++;
    } else if (BULLET.test(line)) out.push(h("ul", {}, items(BULLET)));
    else if (NUMBER.test(line)) out.push(h("ol", { start: line.trim().match(/^\d+/)[0] }, items(NUMBER)));
    else if (/^\s{0,3}>/.test(line)) out.push(h("blockquote", {}, markdown(run((l) => /^\s{0,3}>/.test(l)).map((l) => l.replace(/^\s{0,3}>\s?/, "")).join("\n"))));
    else if (isTable(line, lines[i + 1])) {
      i += 2;
      const rows = run((l) => l.includes("|"));
      out.push(h("table", {}, h("thead", {}, h("tr", {}, cells(line).map((c) => h("th", {}, c)))), h("tbody", {}, rows.map((r) => h("tr", {}, cells(r).map((c) => h("td", {}, c)))))));
    } else {
      const words = [lines[i++], ...run((l, next) => l.trim() && !BULLET.test(l) && !NUMBER.test(l) && !HEADING.test(l) && !l.startsWith("```") && !isTable(l, next))];
      out.push(h("p", {}, inline(words.join("\n"))));
    }
  }
  return out;
}
