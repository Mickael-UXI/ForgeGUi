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

function pattern(text) {
  const [from, to] = (language === "pt" && PT_PATTERNS.find(([test]) => test.test(text))) || [];
  return from ? text.replace(from, to) : text;
}
