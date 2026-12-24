// English is the key; Portuguese is looked up. Messages of the server pass through here as well.

import { PT, PT_PATTERNS } from "./pt.js";

export let language = "en";
let words = {};

export function setLanguage(choice) {
  language = choice === "auto" ? (navigator.language.toLowerCase().startsWith("pt") ? "pt" : "en") : choice;
  words = language === "pt" ? PT : {};
  document.documentElement.lang = language === "pt" ? "pt-BR" : "en";
}

export function t(text, values = {}) {
  const found = words[text] ?? pattern(text);
  return found.replace(/\{(\w+)\}/g, (whole, name) => values[name] ?? whole);
}

/** The translation of a word from the program, or null when there is none in this language. */
export const known = (text) => (language === "en" ? text : words[text] ?? null);

/** A name such as `rotation_deg` in plain words. */
export function plain(name) {
  const text = name.replaceAll("_", " ");
  const said = t(text);
  return said.charAt(0).toUpperCase() + said.slice(1);
}

function pattern(text) {
  if (text.includes("\n")) return text.split("\n").map((line) => words[line] ?? pattern(line)).join("\n");
  const [from, to] = (language === "pt" && PT_PATTERNS.find(([test]) => test.test(text))) || [];
  return from ? text.replace(from, to) : text;
}

/** What a provider said, closed like a sentence, so that another one can follow it. */
export const closed = (text) => (/[.!?…:]$/.test(text.trimEnd()) ? text : `${text.trimEnd()}.`);

export const number = (value, digits = 0) => new Intl.NumberFormat(language, { maximumFractionDigits: digits }).format(value);
export const short = (value) => new Intl.NumberFormat(language, { notation: "compact", maximumFractionDigits: 1 }).format(value);
