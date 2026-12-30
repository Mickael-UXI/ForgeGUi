// The achievements: their names and their small pixel medals.

import { h } from "./dom.js";
import { number, short, t } from "./i18n.js";
import { ink } from "./themes.js";

export function achievementName({ of, target }) {
  const n = number(target);
  if (of === "seconds") return target === 3600 ? t("1 hour of vibe coding") : t("{n} hours of vibe coding", { n: number(target / 3600) });
  if (of === "streak") return t("{n} days in a row", { n });
  if (of === "answers") return target === 1 ? t("First answer") : t("{n} answers", { n });
  if (of === "tokens") return t("{n} tokens", { n: short(target) });
  if (of === "goals") return target === 1 ? t("First goal reached in persistent mode") : t("{n} goals reached in persistent mode", { n });
  if (of === "duels") return target === 1 ? t("First duel decided") : t("{n} duels decided", { n });
  if (of === "ultra") return t("First Ultra Code to the end");
  return target === 1 ? t("First export") : t("{n} exports", { n });
}

// m metal, d its edge, l light, s the sign, . nothing. The sign of each kind stands in the middle.
const DISC = ["...dddddd...", ".ddmmmmmmdd.", ".dlmmmmmmmd.", "dlmmmmmmmmmd", "dlmmmmmmmmmd", "dmmmmmmmmmmd", "dmmmmmmmmmmd", "dmmmmmmmmmmd", "dmmmmmmmmmmd", ".dmmmmmmmmd.", ".ddmmmmmmdd.", "...dddddd..."];
const SIGNS = {
  seconds: ["ssssss", ".ssss.", "..ss..", "..ss..", ".ssss.", "ssssss"],
  streak: ["...s..", "..ss..", ".sss.s", ".sssss", "ssssss", ".ssss."],
  answers: ["ssssss", "ssssss", "ssssss", "ssssss", ".ss...", ".s...."],
  tokens: ["..ss..", ".s..s.", "s.ss.s", "s.ss.s", ".s..s.", "..ss.."],
  goals: ["sssss.", "ssssss", "sssss.", "s.....", "s.....", "s....."],
  duels: ["s....s", ".s..s.", "..ss..", "..ss..", "ss..ss", "s....s"],
  ultra: ["ss..ss", "ss..ss", "..ss..", "..ss..", "ss..ss", "ss..ss"],
  exports: ["..ss..", ".ssss.", "ssssss", "..ss..", "..ss..", "..ss.."],
};

export function medal({ of, reached }, size = 4) {
  const canvas = h("canvas", { class: "medal", width: 12 * size, height: 12 * size, "aria-hidden": "true" });
  const ctx = canvas.getContext("2d");
  const colours = reached ? { m: "#d9973f", d: "#7d4a1e", l: "#ffe3a0", s: "#4a260c" } : { m: ink("lift-up"), d: ink("edge-up"), l: ink("raise"), s: ink("edge-hi") };
  const put = (rows, x, y) => rows.forEach((row, j) => [...row].forEach((c, i) => {
    if (c === ".") return;
    ctx.fillStyle = colours[c];
    ctx.fillRect((x + i) * size, (y + j) * size, size, size);
  }));
  put(DISC, 0, 0);
  put(SIGNS[of], 3, 3);
  return canvas;
}
