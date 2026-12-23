// What the marketplace and the panel of the staff both show: kinds, licences, people and things.

import { h, icon } from "./dom.js";
import { language, t } from "./i18n.js";
import { ink } from "./themes.js";

/** kind -> its picture, the name of many of them, and of one. */
export const kinds = () => ({
  model: ["cube", t("3D models"), t("3D model")],
  audio: ["wave", t("Sounds and music"), t("Sound or music")],
  vfx: ["pixels", t("Sprites and effects"), t("Sprite or effect")],
  code: ["code", t("Code"), t("Code")],
  skill: ["skill", t("Skills"), t("Skill")],
  prompt: ["spark", t("Prompts"), t("Prompt")],
  vault: ["vault", t("Notes"), t("Notes")],
  mcp: ["split", t("MCP servers"), t("MCP server")],
  api: ["bolt", t("Services with an API"), t("Service with an API")],
});

const SHORT = { "CC0-1.0": "CC0", "CC-BY-4.0": "CC BY", "CC-BY-SA-4.0": "CC BY-SA", "CC-BY-NC-4.0": "CC BY-NC", MIT: "MIT", "Apache-2.0": "Apache 2.0", "GPL-3.0": "GPL 3.0" };
export const licenceName = (id) => SHORT[id] ?? t("All rights reserved");

/** The licence hangs on a thing where a shop has the price. */
export const hangtag = (licence, big = false) => h("span", { class: big ? "hangtag big" : "hangtag", title: t("Licence") }, licenceName(licence));

export const states = () => ({
  draft: t("Draft"), checking: t("Being checked"), waiting: t("Waits for a moderator"), public: t("Public"), hidden: t("Hidden"),
});

export const day = (when) => new Date(when).toLocaleDateString(language, { dateStyle: "medium" });
export const moment = (when) => new Date(when).toLocaleString(language, { dateStyle: "medium", timeStyle: "short" });

export const fileAt = (item, how, file, more = "") => `/api/market/${item.id}/${how}/${file.id}${more}`;
export const isFilm = (file) => ["mp4", "webm"].includes(file.end);
export const isSound = (file) => ["wav", "mp3", "ogg", "flac"].includes(file.end);

const [ACROSS, DOWN, PIXEL] = [15, 11, 10];

/** Something that has no picture of its own gets a small pixel figure, always the same one. */
function figure(item) {
  let seed = [...item.id].reduce((sum, c) => Math.imul(sum ^ c.charCodeAt(0), 16777619), 2166136261);
  const next = () => {
    seed = Math.imul(seed ^ (seed >>> 15), 2246822507);
    seed ^= seed >>> 13;
    return (seed >>> 0) / 2 ** 32;
  };
  const canvas = h("canvas", { width: ACROSS * PIXEL, height: DOWN * PIXEL, "aria-hidden": "true" });
  const ctx = canvas.getContext("2d");
  const colours = ["straw", "violet", "blue"].sort(() => next() - 0.5);
  for (let y = 2; y < DOWN - 2; y++) {
    for (let x = 4; x <= (ACROSS - 1) / 2; x++) {
      if (next() < 0.42) continue;
      ctx.fillStyle = ink(colours[next() < 0.7 ? 0 : 1]);
      for (const at of new Set([x, ACROSS - 1 - x])) ctx.fillRect(at * PIXEL, y * PIXEL, PIXEL, PIXEL);
    }
  }
  return canvas;
}

/** What one sees of a thing in a list. */
export function sight(item) {
  const box = h("span", { class: "sight" });
  const [picture] = item.shown.filter((f) => !isFilm(f));
  const own = item.kind === "vfx" && item.files.find((f) => ["png", "webp", "gif"].includes(f.end));
  const file = picture ?? own;
  const instead = () => box.replaceChildren(figure(item), icon(kinds()[item.kind][0]));
  if (file) box.append(h("img", { class: picture ? "" : "whole", src: fileAt(item, "picture", file), alt: "", loading: "lazy", onerror: instead }));
  else instead();
  return box;
}

/** A person's picture, or the first letters of the name. */
export function portrait(person) {
  const letters = [...person.name.trim()].slice(0, 2).join("").toUpperCase() || "?";
  const box = h("span", { class: "face", "aria-hidden": "true" }, letters);
  if (person.face) {
    const picture = h("img", { alt: "", src: `/api/market/people/${person.id}/face` });
    picture.onload = () => box.replaceChildren(picture); // until then, and without one, the letters stay
  }
  return box;
}
