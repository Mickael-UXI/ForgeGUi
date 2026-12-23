// Offering something in the marketplace: what it is, its files and pictures, and its licence.

import { call, get, post } from "./api.js";
import { fill, h, icon, toast } from "./dom.js";
import { dropped, sizeOf } from "./files.js";
import { fileAt, hangtag, isFilm, kinds } from "./goods.js";
import { t } from "./i18n.js";

const TEXTS = ["skill", "prompt", "code", "mcp", "vault"]; // kinds that can be only a text
const LINKED = ["api", "mcp"]; // kinds that need an address
const MOST_TAGS = 8;

/** "Pedra, Raposa do Sertão" becomes ["pedra", "raposa-do-sertao"]. */
const tagsOf = (words) => [...new Set(words.split(/[,\n#]/).map((w) => w.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().trim()
  .replace(/[^a-z0-9]+/g, "-").replace(/^-+/, "").slice(0, 24).replace(/-+$/, "")).filter(Boolean))].slice(0, MOST_TAGS);

export class Offer {
  /** `item`: one that is there already. `done(id)`: it was published. `left()`: the person goes back. */
  constructor(app, item, { done, left }) {
    this.app = app;
    this.id = item?.id ?? null;
    this.status = item?.status ?? "draft";
    this.value = { kind: item?.kind ?? "model", title: item?.title ?? "", summary: item?.summary ?? "", description: item?.description ?? "",
      tags: item?.tags ?? [], license: item?.license ?? "CC-BY-4.0", content: item?.content ?? "", link: item?.link ?? null };
    this.files = [...(item?.shown ?? []), ...(item?.files ?? [])];
    this.problems = [];
    this.busy = false;
    this.done = done;
    this.kept = item ? JSON.stringify(this.value) : "";
    this.el = h("div", { class: "offer" }, h("button", { class: "quiet go-back", onclick: left }, icon("back"), t("Back")), h("p", { class: "market-wait" }, h("i", { class: "spin" })));
    app.attempt(async () => {
      [this.choices, this.limits] = await Promise.all([get("/api/market/choices"), get("/api/market/limits")]);
      this.draw();
    });
  }

  draw() {
    const { value } = this;
    const field = (name, label, props, hint) => h("label", { class: "field" }, h("span", {}, label), h("input", { type: "text", value: value[name] ?? "", oninput: (e) => { value[name] = e.target.value; }, ...props }), hint && h("small", {}, hint));
    const area = (name, label, props, hint) => h("label", { class: "field" }, h("span", {}, label), h("textarea", { class: "box", oninput: (e) => { value[name] = e.target.value; }, ...props }, value[name]), hint && h("small", {}, hint));
    const licences = h("fieldset", { class: "licences" }, h("legend", {}, t("What may others do with it?")), Object.entries(this.choices.licences).map(([id, says]) => h("label", {},
      h("input", { type: "radio", name: "licence", value: id, checked: value.license === id, onchange: () => { value.license = id; } }), hangtag(id), h("span", {}, t(says)))));
    fill(this.el, this.el.firstChild, h("h2", {}, this.id ? t("Your offer") : t("Offer something")),
      this.status !== "draft" && h("p", { class: "dim" }, t("Others see it as it was checked. When you change something it goes offline until you publish it again.")),
      this.warn = h("div", { class: "offer-problems", role: "alert" }),
      h("section", {}, h("h3", {}, t("What is it?")), h("div", { class: "chips" }, Object.entries(kinds()).map(([kind, [picture, , one]]) => h("button", { class: "chip", "aria-pressed": String(kind === value.kind),
        disabled: this.files.length > 0 && kind !== value.kind, title: this.files.length > 0 && kind !== value.kind && t("Take the files out first"), onclick: () => { value.kind = kind; this.draw(); } }, icon(picture), one)))),
      h("section", { class: "offer-words" }, field("title", t("Name"), { maxlength: "80", required: true }),
        field("summary", t("In one sentence"), { maxlength: "200" }),
        LINKED.includes(value.kind) && field("link", t("Address"), { type: "text", inputmode: "url", placeholder: "https://", maxlength: "400" }, t("Never put a key into it.")),
        TEXTS.includes(value.kind) && area("content", t("The text itself"), { rows: "10", maxlength: "60000", class: "box code", spellcheck: "false" }, value.kind === "skill" ? t("A whole SKILL.md, or add it below as a file.") : t("Or add it below as a file.")),
        area("description", t("More about it"), { rows: "5", maxlength: "8000" }, t("How it is used, and what is in it. Lists and **bold** work.")),
        field("tags", t("Tags"), { value: value.tags.join(", "), placeholder: t("fox, stone, low poly"), oninput: (e) => { value.tags = tagsOf(e.target.value); } }, t("Up to {n}, with commas between them.", { n: MOST_TAGS }))),
      this.pictures = h("section"), value.kind !== "api" && (this.goods = h("section")), licences,
      h("p", { class: "dim" }, t("Only offer what you made yourself or may pass on. Before it is public the server looks into every file for keys, passwords and programs.")),
      h("footer", { class: "offer-foot" }, this.id && h("span", { class: "dim" }, t("Nobody else sees a draft.")),
        this.keepButton = h("button", { class: "button", disabled: this.busy, onclick: () => this.keep() }, t("Save the draft")),
        this.goButton = h("button", { class: "button main", disabled: this.busy, onclick: () => this.publish() }, this.busy ? h("i", { class: "spin" }) : icon("stall"), t("Publish"))));
    this.drawFiles();
    this.drawProblems();
  }

  drawProblems() {
    fill(this.warn, this.problems.length > 0 && [h("b", {}, t("It is not public yet")), h("ul", {}, this.problems.map((p) => h("li", {}, t(p))))]);
  }

  drawFiles() {
    const most = Math.round(this.limits.file_bytes / 2 ** 20);
    const part = (where, role, title, ends, hint) => where && fill(where, h("h3", {}, title),
      h("ul", { class: role === "preview" ? "offer-files stills" : "offer-files" }, this.files.filter((f) => f.role === role).map((f) => h("li", {},
        f.busy ? h("i", { class: "spin" }) : role === "preview" && !isFilm(f) ? h("img", { src: fileAt({ id: this.id }, "picture", f), alt: "" }) : icon(isFilm(f) ? "film" : "file"),
        h("span", {}, f.name), h("small", {}, sizeOf(f.size)),
        !f.busy && h("button", { class: "quiet small-square", title: t("Take away"), "aria-label": t("Take “{name}” away", { name: f.name }), onclick: () => this.drop(f) }, icon("close"))))),
      this.taker(role, ends), h("small", { class: "dim" }, hint, " ", t("Up to {n} MB each.", { n: most })));
    part(this.pictures, "preview", t("Pictures"), this.choices.previews, t("The first one is what people see in the list."));
    part(this.goods, "file", t("Files"), this.choices.files[this.value.kind], this.choices.files[this.value.kind].map((e) => `.${e}`).join(" "));
  }

  /** A place to let files go, which is a button as well. */
  taker(role, ends) {
    const choose = () => {
      this.field = h("input", { type: "file", multiple: true, accept: ends.map((e) => `.${e}`).join(","), onchange: () => this.add(role, ends, [...this.field.files]) });
      this.field.click();
    };
    const over = (event, on) => {
      if (!event.dataTransfer?.types.includes("Files")) return;
      event.preventDefault();
      event.currentTarget.classList.toggle("over", on);
    };
    return h("button", { class: "taker", onclick: choose, ondragover: (e) => over(e, true), ondragleave: (e) => over(e, false), ondrop: async (e) => {
      over(e, false);
      this.add(role, ends, (await dropped(e.dataTransfer)).map(({ file }) => file));
    } }, icon("plus"), t("Choose files, or let them go here"));
  }

  // --- keeping it ---

  clean() {
    const link = this.value.link?.trim();
    return { ...this.value, title: this.value.title.trim(), link: LINKED.includes(this.value.kind) && link ? link : null, content: TEXTS.includes(this.value.kind) ? this.value.content : "" };
  }

  /** Save what is written. The first time makes the draft that files belong to. */
  async store() {
    const value = this.clean();
    const missing = value.title.length < 3 ? t("Give it a name first.") : LINKED.includes(value.kind) && !/^https:\/\//.test(value.link ?? "") ? t("It needs an address that begins with https://.") : null;
    if (missing) {
      toast(missing, { bad: true });
      this.el.querySelector(value.title.length < 3 ? ".offer-words input" : "[inputmode=url]")?.focus();
      return false;
    }
    const now = JSON.stringify(value);
    if (!this.id) this.id = (await post("/api/market", value)).id;
    else if (now !== this.kept) await call("PUT", `/api/market/${this.id}`, value);
    else return true;
    this.kept = now;
    this.status = "draft"; // the database does the same
    return true;
  }

  keep() {
    return this.app.attempt(async () => {
      if (await this.store()) toast(t("The draft is saved"));
    });
  }

  async add(role, ends, found) {
    const most = this.limits.file_bytes;
    const good = found.filter((f) => f.size > 0 && f.size <= most && ends.includes(f.name.split(".").at(-1).toLowerCase()));
    if (good.length < found.length) toast(t("Some files were left out."), { hint: t("Only {ends}, up to {n} MB each.", { ends: ends.map((e) => `.${e}`).join(" "), n: Math.round(most / 2 ** 20) }), bad: true });
    if (!good.length || !(await this.app.attempt(() => this.store()))) return;
    if (!(await this.offline())) return;
    for (const file of good) {
      const row = { name: file.name, size: file.size, role, busy: true };
      this.files.push(row);
      this.drawFiles();
      const query = new URLSearchParams({ name: file.name, role, position: String(Math.min(this.files.length, 99)) });
      const kept = await this.app.attempt(() => call("POST", `/api/market/${this.id}/files?${query}`, file));
      if (kept) Object.assign(row, kept, { busy: false });
      else this.files = this.files.filter((f) => f !== row);
      this.drawFiles();
      if (!kept) break; // the next one would most likely fail in the same way
    }
  }

  /** Files only change in a draft. */
  async offline() {
    if (this.status === "draft") return true;
    return this.app.attempt(async () => {
      await post(`/api/market/${this.id}/withdraw`);
      this.status = "draft";
      return true;
    });
  }

  async drop(file) {
    if (!(await this.offline())) return;
    await this.app.attempt(async () => {
      await call("DELETE", `/api/market/${this.id}/files/${file.id}`);
      this.files = this.files.filter((f) => f !== file);
      this.draw(); // the kind can be changed again when there are none
    });
  }

  async publish() {
    if (this.files.some((f) => f.busy)) return toast(t("Wait until the files are there."), { bad: true });
    this.hold(true);
    const said = await this.app.attempt(async () => {
      if (!(await this.store()) || !(await this.offline())) return null;
      return post(`/api/market/${this.id}/publish`);
    });
    this.hold(false);
    if (!said) return undefined;
    this.problems = said.problems;
    if (said.problems.length) {
      this.drawProblems();
      return this.warn.scrollIntoView({ block: "center" });
    }
    toast(said.status === "waiting" ? t("A moderator looks at it before it is public.") : t("It is public now"));
    return this.done(this.id);
  }

  hold(on) {
    this.busy = on;
    this.keepButton.disabled = this.goButton.disabled = on;
    this.goButton.firstChild.replaceWith(on ? h("i", { class: "spin" }) : icon("stall"));
  }
}
