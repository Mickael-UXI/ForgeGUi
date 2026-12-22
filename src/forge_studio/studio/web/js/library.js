// The sounds and pictures of the open project, newest first.

import { post, tool } from "./api.js";
import { fill, h, icon, toast } from "./dom.js";
import { number, t } from "./i18n.js";

export class Library {
  /** `use(file)` is called when a file is chosen; `line(file)` says a few words about it. */
  constructor(app, kinds, { use, line }) {
    this.app = app;
    this.kinds = kinds;
    this.use = use;
    this.line = line;
    this.el = h("section", { class: "library" });
    this.files = [];
  }

  async load() {
    if (!this.app.state.stage.project) this.files = [];
    else {
      const found = await this.app.attempt(() => tool("forge_list_media"));
      this.files = (found?.data.files ?? []).filter((f) => this.kinds.includes(f.kind));
    }
    this.draw();
  }

  draw() {
    fill(this.el, h("h3", {}, t("In this project")), this.files.length
      ? h("div", { class: "clips" }, this.files.map((file) => h("div", { class: "line" },
        h("button", { onclick: () => this.use(file) }, this.picture(file), h("span", {}, file.name), h("span", { class: "size" }, this.line(file))),
        h("button", { class: "quiet small-square", title: t("Show file"), "aria-label": t("Show “{name}” in its folder", { name: file.name }), onclick: () => this.app.reveal(file.path) }, icon("folder")),
        h("button", { class: "quiet small-square", title: t("Delete"), "aria-label": t("Delete “{name}”", { name: file.name }), onclick: () => this.remove(file) }, icon("trash")))))
      : h("p", { class: "dim" }, t("What you save is listed here. The agents can add files too.")));
  }

  picture(file) {
    if (["sound", "music", "video"].includes(file.kind)) return icon("play");
    return h("img", { class: ["sprite", "vfx"].includes(file.kind) ? "thumb" : "thumb smooth", src: addressOf(file), alt: "", loading: "lazy" });
  }

  remove(file) {
    return this.app.attempt(async () => {
      await post("/api/media/bin", { kind: file.kind, name: file.name });
      toast(t("“{name}” is in the project’s bin", { name: file.name }));
    });
  }
}

export const addressOf = ({ kind, name }) => `/api/media/${kind}/${encodeURIComponent(name)}`;

export const seconds = (value) => `${number(value, 2)} s`;
