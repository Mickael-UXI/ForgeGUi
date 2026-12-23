// Blender is missing: bring it with one click, or say where it is.

import { post } from "./api.js";
import { h, outside } from "./dom.js";
import { number, t } from "./i18n.js";

const MB = 1e6;

/** What can be done now. Drawn again at each `blender_setup` event. */
export function blenderHelp(app) {
  const { phase, possible, version, done, total, problem } = app.state.blender_setup;
  const install = () => app.attempt(() => post("/api/blender/install"));
  if (phase === "downloading") {
    return h("div", { class: "fetching" }, h("p", { role: "status" }, t("Downloading Blender…")),
      h("progress", { max: String(total || 1), value: String(done), "aria-label": t("Downloading Blender…") }),
      h("div", { class: "row" }, h("span", { class: "size" }, total ? t("{n} of {m} MB", { n: number(done / MB), m: number(total / MB) }) : ""), h("div", { class: "push" }),
        h("button", { class: "button", onclick: () => app.attempt(() => post("/api/blender/cancel")) }, t("Cancel"))));
  }
  if (phase === "unpacking") return h("div", { class: "fetching" }, h("p", { role: "status" }, t("Unpacking Blender. This takes a minute.")), h("progress", { "aria-label": t("Unpacking Blender. This takes a minute.") }));
  return h("div", { class: "fetching" },
    phase === "failed" && h("div", { role: "alert" }, h("p", { class: "bad" }, t(problem.message)), problem.hint && h("p", {}, t(problem.hint))),
    possible ? [h("button", { class: "button main", onclick: install }, phase === "failed" ? t("Try again") : t("Install Blender for me")),
      h("p", { class: "size" }, t("Blender {v}, about 400 MB from blender.org. It is checked, and needs no administrator rights.", { v: version }))]
      : h("p", {}, outside("https://www.blender.org/download/", t("Download Blender"))));
}
