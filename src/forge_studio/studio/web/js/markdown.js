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

export function markdown(text) {
  const out = [];
  const lines = text.split("\n");
  let i = 0;
  const run = (test) => {
    const from = i;
    while (i < lines.length && test(lines[i])) i++;
    return lines.slice(from, i);
  };
  const bullet = (l) => /^\s*[-*+]\s+/.test(l);
  const number = (l) => /^\s*\d+[.)]\s+/.test(l);
  const heading = (l) => /^#{1,6}\s+/.test(l);
  while (i < lines.length) {
    const line = lines[i];
    if (!line.trim()) i++;
    else if (line.startsWith("```")) {
      i++;
      const code = run((l) => !l.startsWith("```"));
      i++;
      out.push(h("pre", {}, h("code", {}, code.join("\n"))));
    } else if (heading(line)) {
      out.push(h("h3", {}, inline(line.replace(/^#+\s+/, ""))));
      i++;
    } else if (bullet(line)) {
      out.push(h("ul", {}, run(bullet).map((l) => h("li", {}, inline(l.replace(/^\s*[-*+]\s+/, ""))))));
    } else if (number(line)) {
      out.push(h("ol", { start: line.trim().match(/^\d+/)[0] },
        run(number).map((l) => h("li", {}, inline(l.replace(/^\s*\d+[.)]\s+/, ""))))));
    } else {
      const text = run((l) => l.trim() && !bullet(l) && !number(l) && !heading(l) && !l.startsWith("```"));
      out.push(h("p", {}, inline(text.join("\n"))));
    }
  }
  return out;
}
