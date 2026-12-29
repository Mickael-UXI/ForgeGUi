// Skills: instructions that agents read when a task calls for them. On, off, and your own.

import { banner } from "../banners.js";
import { call, get } from "../api.js";
import { confirm, fill, h, icon, toast } from "../dom.js";
import { plain, t } from "../i18n.js";
import { markdown } from "../markdown.js";
import { deal, move } from "../motion.js";
import { CodeBox } from "../codebox.js";

const START = `---
name: my-skill
description: Says what this skill helps with and when to use it. Use when the user asks for … Do not use for …
metadata:
  area: Your own
---

# My skill

1. First look at …
2. Then make …

## Done means

- …
`;

export class Area {
  constructor(app, root) {
    this.app = app;
    root.className = "skills";
    this.words = "";
    root.append(
      h("div", { class: "skill-list" },
        banner("skills", t("Skills")), h("header", {}, h("div", { class: "row" },
          h("button", { class: "button", onclick: () => this.pick() }, icon("folder"), t("Add a file")), h("button", { class: "button", onclick: () => this.write() }, icon("plus"), t("New skill")))),
        h("p", { class: "dim" }, t("A skill is a recipe that Claude, ChatGPT and the others read when a task calls for it.")),
        h("input", { type: "search", placeholder: t("Search skills"), "aria-label": t("Search skills"), oninput: (e) => { this.words = e.target.value.trim().toLowerCase(); this.drawList(); } }),
        this.list = h("div", { class: "groups" })),
      this.page = h("div", { class: "skill-page", tabindex: "-1" }));
  }

  async show() {
    await this.load();
    deal(this.list.querySelectorAll(".line"), { each: 16 });
  }

  take(event) {
    if (event.kind === "preferences" && this.all) this.load();
  }

  async load() {
    const found = await this.app.attempt(() => get("/api/skills"));
    this.all = found?.skills ?? [];
    this.now = this.all.some((s) => s.name === this.now) ? this.now : this.all[0]?.name;
    this.drawList();
    if (!this.box) this.drawPage();
  }

  drawList() {
    const fits = this.all.filter((s) => `${title(s)} ${s.name} ${s.description}`.toLowerCase().includes(this.words));
    const groups = Map.groupBy(fits, (s) => s.area);
    fill(this.list, ...(fits.length ? [...groups].map(([area, all]) => h("section", {}, h("h3", {}, area === "2d" ? "2D" : plain(area)), all.map((s) => h("div", { class: s.name === this.now ? "line now" : "line" },
      h("button", { onclick: () => { this.box = null; this.now = s.name; this.drawList(); this.drawPage(); } }, h("span", {}, title(s))), this.toggle(s))))) : [h("p", { class: "dim" }, t("No skill fits these words."))]));
  }

  toggle(skill) {
    return h("label", { class: "switch only", title: skill.on ? t("The agents can use it") : t("Turned off") }, h("input", { type: "checkbox", checked: skill.on, "aria-label": t("Use the skill “{name}”", { name: title(skill) }), onchange: (e) => {
      const off = this.app.state.preferences.skills_off.filter((n) => n !== skill.name);
      this.app.prefer({ skills_off: e.target.checked ? off : [...off, skill.name] });
    } }));
  }

  drawPage() {
    const skill = this.all.find((s) => s.name === this.now);
    if (!skill) return fill(this.page);
    this.page.scrollTop = 0;
    if (this.read && this.read !== skill.name) move(this.page, { opacity: 0, transform: "translateX(18px)" }, { ms: 220 }); // another recipe
    this.read = skill.name;
    return fill(this.page,
      h("header", {}, h("div", {}, h("h2", {}, title(skill)), h("p", { class: "dim" }, skill.description)),
        h("div", { class: "row" }, h("button", { class: "button main", onclick: () => { this.app.go("home"); this.app.composer.insert(t("Use the skill {name}.", { name: skill.name })); } }, t("Use it now")),
          h("button", { class: "button", onclick: () => this.write(skill) }, icon("pen"), skill.own ? t("Edit") : t("Make my own version")),
          skill.own && h("button", { class: "button bad", onclick: () => this.remove(skill) }, icon("trash"), skill.shipped ? t("Back to the original") : t("Delete")))),
      skill.files.length > 0 && h("details", { class: "skill-files" }, h("summary", {}, t("Files that agents read with it: {count}", { count: skill.files.length })),
        h("ul", {}, skill.files.map((f) => h("li", {}, f)))),
      h("article", { class: "body" }, markdown(skill.body)));
  }

  /** A .skill or .zip file. The server only unpacks it. */
  pick() {
    const input = h("input", { type: "file", accept: ".skill,.zip", onchange: () => this.app.attempt(async () => {
      if (!input.files[0]) return;
      const { name } = await call("POST", "/api/skills/file", new Blob([input.files[0]]));
      this.box = null;
      this.now = name;
      await this.load();
      toast(t("The skill is added"));
    }) });
    input.click();
  }

  write(skill) {
    this.box = new CodeBox({ save: () => this.save() });
    this.box.open(skill ? `---\nname: ${skill.name}\ndescription: ${JSON.stringify(skill.description)}\nmetadata:\n  area: ${JSON.stringify(skill.area)}\n---\n\n${skill.body}\n` : START, "SKILL.md");
    fill(this.page, h("header", {}, h("div", {}, h("h2", {}, skill ? title(skill) : t("New skill")), h("p", { class: "dim" }, t("The description decides when an agent reads it. Say when to use it, and when not."))),
      h("div", { class: "row" }, h("button", { class: "button", onclick: () => { this.box = null; this.drawPage(); } }, t("Cancel")), h("button", { class: "button main", onclick: () => this.save() }, t("Save the skill")))), this.box.el);
    this.box.focus();
  }

  save() {
    if (!this.box) return undefined;
    return this.app.attempt(async () => {
      const { name } = await call("PUT", "/api/skills", { text: this.box.text });
      this.box = null;
      this.now = name;
      await this.load();
      toast(t("The skill is saved"));
    });
  }

  async remove(skill) {
    if (!(await confirm(t("Delete “{name}”?", { name: title(skill) }), t("This cannot be undone."), { go: t("Delete"), keep: t("Keep it"), close: t("Close") }))) return;
    await this.app.attempt(async () => {
      await call("DELETE", `/api/skills/${skill.name}`);
      await this.load();
    });
  }
}

/** Skills whose name does not read well as it is. */
const NAMES = {
  "animar-roblox-r6": "Roblox: R6 animation", "roblox-animacao-pro": "Roblox: combat animation",
  "roblox-gui-pro": "Roblox: interfaces", "roblox-modelagem-pro": "Roblox: models", "roblox-vfx-pro": "Roblox: effects",
  "forgegui-mega-studio": "Roblox: mega studio", "roblox-trailer-studio": "Roblox: trailers", "forge-roblox-scripts": "Roblox: scripts", "forge-roblox-remotes": "Roblox: safe remotes",
  "forge-roblox-saves": "Roblox: saving", "forge-roblox-shop": "Roblox: shop and passes", "forge-roblox-performance": "Roblox: performance",
};

/** "forge-uv-and-texel-density" is read as "UV and texel density". */
function title({ name }) {
  const words = name.replace(/^forge-/, "").replaceAll("-", " ").replace(/\b(uv|qc|pbr|ai|lods?|3d|vfx|sfx)\b/g, (w) => (w === "lods" ? "LODs" : w.toUpperCase()));
  return t(NAMES[name] ?? words[0].toUpperCase() + words.slice(1));
}
