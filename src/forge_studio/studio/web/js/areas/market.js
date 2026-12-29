// The marketplace: things that people share, with what their licence allows.

import { call, get, post, tool } from "../api.js";
import { banner } from "../banners.js";
import { confirm, dialog, fill, h, icon, outside, toast } from "../dom.js";
import { sizeOf } from "../files.js";
import { day, fileAt, hangtag, isFilm, isSound, kinds, moment, portrait, sight, states } from "../goods.js";
import { short, t } from "../i18n.js";
import { markdown } from "../markdown.js";
import { deal } from "../motion.js";
import { Offer } from "../offer.js";

const SEARCH_MS = 300;
const MODEL = /\.(glb|gltf|fbx|obj|stl)$/i;
const NO_LOOK = { which: "all", kind: "", words: "", tag: "", order: "new", by: "" };

export class Area {
  constructor(app, root) {
    this.app = app;
    this.look = { ...NO_LOOK };
    this.items = [];
    this.turn = 0; // the newest question; answers to older ones are not shown
    this.sound = new Audio();
    this.sound.onended = this.sound.onpause = () => this.drawHeard();
    root.className = "market";
    root.append(
      h("nav", { class: "market-side", "aria-label": t("Marketplace") }, banner("market", t("Marketplace")), this.side = h("div", { class: "side-links" })),
      this.page = h("div", { class: "market-page", tabindex: "-1" }));
  }

  get person() {
    return this.app.state.cloud.person;
  }

  hide() {
    this.sound.pause();
  }

  show(item) {
    if (!this.app.state.cloud.required) return this.drawMissing();
    this.drawSide();
    if (item) return this.open(item);
    if (this.offer || this.item) return undefined; // as it was left
    return this.browse();
  }

  take(event) {
    if (event.kind === "cloud" && this.item && !this.offer) this.open(this.item.id);
  }

  drawMissing() {
    return fill(this.page, h("div", { class: "nothing" }, icon("stall"), h("h2", {}, t("The marketplace is not connected")),
      h("p", {}, t("It needs the online part of Forge Studio, which its owner sets up once. The page docs/cloud.md shows how."))));
  }

  // --- the list ---

  drawSide() {
    const { look } = this;
    const list = !this.offer && !this.item;
    const link = (picture, name, change, now) => h("button", { "aria-current": list && now && "page", onclick: () => this.go(change) }, icon(picture), h("span", {}, name));
    fill(this.side,
      link("stall", t("Everything"), { which: "all", kind: "" }, look.which === "all" && !look.kind),
      Object.entries(kinds()).map(([kind, [picture, many]]) => link(picture, many, { which: "all", kind }, look.which === "all" && look.kind === kind)),
      h("hr"),
      link("star", t("Saved by you"), { which: "kept", kind: "" }, look.which === "kept"),
      link("pen", t("Offered by you"), { which: "mine", kind: "" }, look.which === "mine"));
  }

  go(change) {
    if (this.offer?.busy) return undefined;
    this.look = { ...this.look, words: "", tag: "", by: "", ...change };
    this.offer = this.item = null;
    this.page.scrollTop = 0;
    this.drawSide();
    return this.browse();
  }

  drawTop() {
    const { look } = this;
    const orders = { new: t("Newest first"), loved: t("Most liked"), taken: t("Most downloaded") };
    const filter = look.tag ? `#${look.tag}` : look.by && t("From {name}", { name: look.byName });
    return h("header", { class: "market-top" },
      h("input", { type: "search", value: look.words, placeholder: t("Search the marketplace"), "aria-label": t("Search the marketplace"), oninput: (e) => {
        look.words = e.target.value.trim();
        clearTimeout(this.timer);
        this.timer = setTimeout(() => this.browse(), SEARCH_MS);
      } }),
      look.which !== "mine" && h("select", { "aria-label": t("Order"), onchange: (e) => { look.order = e.target.value; this.browse(); } },
        Object.entries(orders).map(([id, name]) => h("option", { value: id, selected: look.order === id }, name))),
      filter && h("button", { class: "chip", "aria-pressed": "true", title: t("Take this filter away"), onclick: () => this.go({}) }, filter, icon("close")),
      h("button", { class: "button main", onclick: () => this.write() }, icon("plus"), t("Offer something")));
  }

  async browse(skip = 0) {
    const turn = ++this.turn;
    if (!skip) {
      if (!this.page.querySelector(".market-top") || this.drawn !== this.key()) {
        fill(this.page, this.drawTop(), this.shelf = h("div", { class: "wares-holder" }));
        this.drawn = this.key();
      }
      fill(this.shelf, h("p", { class: "market-wait", role: "status" }, h("i", { class: "spin" }), t("Looking …")));
    }
    const { which, kind, words, tag, order, by } = this.look;
    const asked = Object.entries({ which, kind, words, tag, order, by, skip }).filter(([, value]) => value);
    try {
      const { items, more } = await get(`/api/market?${new URLSearchParams(asked)}`);
      if (turn !== this.turn) return;
      this.items = skip ? [...this.items, ...items] : items;
      this.drawShelf(more);
    } catch (error) {
      if (turn === this.turn) fill(this.shelf, this.problem(error, () => this.browse(skip)));
    }
  }

  key() {
    const { which, kind, tag, by } = this.look;
    return [which, kind, tag, by].join();
  }

  problem(error, again) {
    return h("div", { class: "nothing", role: "alert" }, h("p", {}, t(error.message)), error.hint && h("p", {}, t(error.hint)), h("button", { class: "button", onclick: again }, t("Try again")));
  }

  drawShelf(more) {
    const { which, kind, words, tag, by } = this.look;
    if (!this.items.length) {
      const text = words || tag || by || kind ? t("Nothing here fits. Try other words or another kind.")
        : which === "kept" ? t("What you save with the star stays here.")
          : which === "mine" ? t("Your drafts and what you published stay here.") : t("Nobody has offered anything yet. You can be the first.");
      return fill(this.shelf, h("div", { class: "nothing" }, h("p", {}, text)));
    }
    const known = new Set([...this.shelf.querySelectorAll(".thing")].map((el) => el.dataset.id));
    fill(this.shelf, h("ul", { class: "wares" }, this.items.map((item) => this.thing(item))),
      more && h("button", { class: "button further", onclick: (e) => { e.target.disabled = true; this.browse(this.items.length); } }, t("Show more")));
    return deal([...this.shelf.querySelectorAll(".thing")].filter((el) => !known.has(el.dataset.id)), { each: 45 });
  }

  thing(item) {
    const heard = item.kind === "audio" && item.files.find(isSound);
    return h("li", { class: "thing", "data-id": item.id },
      h("button", { class: "thing-open", onclick: () => this.open(item.id) }, sight(item), h("b", {}, item.title),
        this.look.which === "mine" ? h("small", { class: `state-${item.status}` }, states()[item.status])
          : h("small", {}, item.by.name)),
      hangtag(item.license),
      heard && h("button", { class: "quiet square listen", "data-sound": item.id, title: t("Listen"), "aria-label": t("Listen to “{name}”", { name: item.title }), onclick: () => this.listen(item, heard) }, icon("play")),
      h("small", { class: "counts" }, icon("heart"), short(item.likes), icon("download"), short(item.downloads)));
  }

  listen(item, file) {
    const same = this.heard === item.id && !this.sound.paused;
    this.sound.pause();
    this.heard = same ? null : item.id;
    if (!same) {
      this.sound.src = fileAt(item, "play", file);
      this.app.attempt(() => this.sound.play());
    }
    this.drawHeard();
  }

  drawHeard() {
    for (const button of this.page.querySelectorAll("[data-sound]")) fill(button, icon(button.dataset.sound === this.heard && !this.sound.paused ? "pause" : "play"));
  }

  // --- one thing ---

  async open(id) {
    this.sound.pause();
    const turn = ++this.turn;
    this.offer = null;
    if (this.item?.id !== id) {
      this.item = { id };
      this.page.scrollTop = 0;
      fill(this.page, h("p", { class: "market-wait", role: "status" }, h("i", { class: "spin" }), t("Looking …")));
    }
    this.drawSide();
    try {
      const item = await get(`/api/market/${id}`);
      if (turn !== this.turn) return;
      this.item = item;
      this.drawItem();
    } catch (error) {
      if (turn === this.turn) fill(this.page, this.back(), this.problem(error, () => this.open(id)));
    }
  }

  back() {
    return h("button", { class: "quiet go-back", onclick: () => {
      this.item = this.drawn = null;
      this.drawSide();
      this.browse();
    } }, icon("back"), t("Back to the list"));
  }

  drawItem() {
    const { item } = this;
    const [, , one] = kinds()[item.kind];
    const by = h("button", { class: "by", onclick: () => this.go({ which: "all", kind: "", by: item.by.id, byName: item.by.name }) }, portrait(item.by), h("span", {}, item.by.name));
    const mark = (table, on, picture, name, count) => h("button", { class: "button", "aria-pressed": String(on), onclick: () => this.mark(table, !on) }, icon(picture), name, count && h("span", { class: "dim" }, count));
    fill(this.page, this.back(), (item.mine || item.status !== "public") && this.standing(),
      h("article", { class: "goods" },
        h("div", { class: "goods-main" }, this.gallery(),
          h("div", { class: "body" }, item.description ? markdown(item.description) : h("p", {}, item.summary)),
          item.content && this.text(), this.talk()),
        h("aside", { class: "goods-side" },
          h("p", { class: "dim" }, one, item.published_at && `, ${day(item.published_at)}`),
          h("h2", {}, item.title), item.summary && item.description && h("p", {}, item.summary), by,
          h("div", { class: "licence" }, hangtag(item.license, true), h("p", {}, t(item.says))),
          h("div", { class: "goods-do" }, this.actions()),
          h("div", { class: "row" }, mark("likes", item.liked, "heart", t("Like"), short(item.likes)), mark("favourites", item.kept, "star", item.kept ? t("Saved") : t("Save")),
            !item.mine && h("button", { class: "quiet", onclick: () => this.report() }, icon("flag"), t("Report"))),
          item.files.length > 0 && h("section", {}, h("h3", {}, t("Files")), h("ul", { class: "goods-files" }, item.files.map((f) => h("li", {}, h("span", {}, f.name), h("small", {}, sizeOf(f.size)))))),
          item.link && h("section", {}, h("h3", {}, t("Address")), outside(item.link, item.link, "goods-link"), h("p", { class: "dim" }, t("It leads out of Forge Studio. Nobody here looks after that page."))),
          item.tags.length > 0 && h("div", { class: "chips" }, item.tags.map((tag) => h("button", { class: "chip", onclick: () => this.go({ which: "all", kind: "", tag }) }, `#${tag}`))),
          h("p", { class: "dim" }, t("{n} downloads", { n: short(item.downloads) })))));
  }

  /** What only the owner and the staff see of it. */
  standing() {
    const { item } = this;
    const staff = ["moderator", "admin"].includes(this.person.role) && !item.mine;
    const can = item.mine && item.status !== "hidden" && item.status !== "checking";
    return h("div", { class: `standing ${item.status}` },
      h("div", {}, h("b", {}, states()[item.status]), item.note && h("p", {}, t(item.note)), item.status === "draft" && !item.note && h("p", {}, t("Only you see it until you publish it."))),
      h("div", { class: "row" },
        can && h("button", { class: "button", onclick: () => this.write(item) }, icon("pen"), item.status === "draft" ? t("Go on writing") : t("Edit")),
        can && item.status !== "draft" && h("button", { class: "button", onclick: () => this.withdraw() }, t("Take it offline")),
        item.mine && h("button", { class: "button bad", onclick: () => this.remove() }, icon("trash"), t("Delete")),
        staff && h("button", { class: "button", onclick: () => this.app.go("staff", item.status === "hidden" ? "hidden" : "waiting") }, icon("shield"), t("Decide about it"))));
  }

  gallery() {
    const { item } = this;
    const stills = [...item.shown, ...(item.kind === "vfx" ? item.files.filter((f) => ["png", "webp", "gif", "mp4", "webm"].includes(f.end)) : [])];
    const sounds = item.kind === "audio" ? item.files.filter(isSound) : [];
    const stage = h("div", { class: "goods-stage" });
    const put = (file) => fill(stage, isFilm(file) ? h("video", { controls: true, preload: "metadata", src: fileAt(item, "play", file) }) : h("img", { src: fileAt(item, "picture", file, "?large"), alt: file.name, onerror: () => fill(stage, h("p", { class: "dim" }, t("This picture could not be loaded."))) }));
    if (stills.length) put(stills[0]);
    else if (!sounds.length) stage.append(sight(item));
    const choose = (file) => h("button", { title: file.name, "aria-label": t("Show {name}", { name: file.name }), onclick: () => put(file) }, isFilm(file) ? icon("film") : h("img", { src: fileAt(item, "picture", file), alt: "", loading: "lazy", onerror: (e) => e.target.replaceWith(icon("picture")) }));
    return [stage.childElementCount > 0 && stage, stills.length > 1 && h("div", { class: "goods-stills" }, stills.map(choose)),
      sounds.length > 0 && h("ul", { class: "goods-sounds" }, sounds.map((f) => h("li", {}, h("span", {}, f.name), h("audio", { controls: true, preload: "none", src: fileAt(item, "play", f) }))))];
  }

  text() {
    const { content } = this.item;
    const copy = () => this.app.attempt(async () => {
      await navigator.clipboard.writeText(content);
      toast(t("Copied"));
    });
    return h("section", { class: "goods-text" }, h("header", {}, h("h3", {}, t("The text")), h("button", { class: "quiet", onclick: copy }, icon("copy"), t("Copy"))), h("pre", { tabindex: "0" }, content));
  }

  actions() {
    const { item } = this;
    const something = item.files.length > 0 || item.content;
    const get_ = (main) => h("button", { class: main ? "button main" : "button", onclick: (e) => this.fetch(e.currentTarget) }, icon("download"), t("Download"));
    if (item.kind === "skill") return [h("button", { class: "button main", onclick: () => this.learn() }, icon("plus"), t("Add to my skills")), get_()];
    if (item.kind === "prompt" && item.content) return [h("button", { class: "button main", onclick: () => { this.app.go("home"); this.app.composer.insert(item.content); } }, t("Put it into the message")), get_()];
    if (item.kind === "model" && item.files.some((f) => MODEL.test(f.name))) return [get_(true), h("button", { class: "button", onclick: (e) => this.bring(e.currentTarget) }, icon("cube"), t("Put it into the scene"))];
    return something && get_(true);
  }

  /** Something that takes a while, with its button off meanwhile. */
  async busy(button, work) {
    button.disabled = true;
    try {
      return await this.app.attempt(work);
    } finally {
      button.disabled = false;
    }
  }

  fetch(button) {
    return this.busy(button, async () => {
      const { folder } = await post(`/api/market/${this.item.id}/take`);
      toast(t("Downloaded"), { hint: folder, action: h("button", { class: "button", onclick: () => this.app.reveal(folder) }, icon("folder"), t("Show in folder")) });
    });
  }

  bring(button) {
    return this.busy(button, async () => {
      const { folder, files } = await post(`/api/market/${this.item.id}/take`);
      const { warnings } = await tool("forge_import_model", { path: `${folder}/${files.find((name) => MODEL.test(name))}` });
      this.app.go("studio");
      toast(t("“{name}” is in the scene", { name: this.item.title }), { hint: warnings?.[0] });
    });
  }

  async learn() {
    const { item } = this;
    const sure = await confirm(t("Add “{name}” to your skills?", { name: item.title }), t("The agents will follow what it says. Read it first, and add only what you trust. Nothing in it is run by the app."), { go: t("Add it"), keep: t("Not now"), close: t("Close") });
    if (!sure) return;
    await this.app.attempt(async () => {
      await post(`/api/market/${item.id}/skill`);
      toast(t("The skill is added"), { action: h("button", { class: "button", onclick: () => this.app.go("skills") }, t("See it")) });
    });
  }

  mark(table, on) {
    return this.app.attempt(async () => {
      await call("PUT", `/api/market/${this.item.id}/${table}`, { on });
      if (table === "likes") Object.assign(this.item, { liked: on, likes: this.item.likes + (on ? 1 : -1) });
      else this.item.kept = on;
      const at = this.page.scrollTop;
      this.drawItem();
      this.page.scrollTop = at;
    });
  }

  withdraw() {
    return this.app.attempt(async () => {
      await post(`/api/market/${this.item.id}/withdraw`);
      await this.open(this.item.id);
    });
  }

  async remove() {
    if (!(await confirm(t("Delete “{name}”?", { name: this.item.title }), t("Its files, likes and comments go too. This cannot be undone."), { go: t("Delete"), keep: t("Keep it"), close: t("Close") }))) return;
    await this.app.attempt(async () => {
      await call("DELETE", `/api/market/${this.item.id}`);
      toast(t("Deleted"));
      this.go({ which: "mine" });
    });
  }

  // --- what people say ---

  talk() {
    const { item } = this;
    const box = h("textarea", { class: "box", rows: "2", maxlength: "1000", placeholder: t("Say something kind or useful"), "aria-label": t("Your comment") });
    const say = (event) => {
      event.preventDefault();
      const body = box.value.trim();
      if (body) this.busy(event.submitter ?? box, async () => { await post(`/api/market/${item.id}/comments`, { body }); await this.open(item.id); });
    };
    return h("section", { class: "remarks" }, h("h3", {}, t("Comments")),
      this.person.muted ? h("p", { class: "dim" }, t("You are muted in the marketplace.")) : item.status === "public" && h("form", { onsubmit: say }, box, h("button", { class: "button" }, t("Send"))),
      item.comments.length ? h("ul", {}, item.comments.map((c) => h("li", { class: c.hidden ? "gone" : "" }, portrait(c.by),
        h("div", {}, h("p", { class: "dim" }, h("b", {}, c.by.name), " ", moment(c.created_at), c.hidden && `, ${t("hidden")}`), h("p", {}, c.body)),
        c.mine ? h("button", { class: "quiet small-square", title: t("Delete"), "aria-label": t("Delete your comment"), onclick: () => this.uncomment(c) }, icon("trash"))
          : h("button", { class: "quiet small-square", title: t("Report"), "aria-label": t("Report the comment of {name}", { name: c.by.name }), onclick: () => this.report(c) }, icon("flag")))))
        : h("p", { class: "dim" }, t("No comments yet.")));
  }

  uncomment(comment) {
    return this.app.attempt(async () => {
      await call("DELETE", `/api/market/comments/${comment.id}`);
      await this.open(this.item.id);
    });
  }

  report(comment) {
    const reasons = { stolen: t("It was made by somebody else"), harmful: t("It can do harm"), key: t("It shows a key or a password"), offensive: t("It insults or hurts people"), spam: t("It is advertising or a fraud"), other: t("Something else") };
    const details = h("textarea", { class: "box", rows: "3", maxlength: "500" });
    const send = (event) => {
      event.preventDefault();
      const reason = new FormData(event.target).get("reason");
      this.busy(event.submitter, async () => {
        await post(`/api/market/${this.item.id}/reports`, { reason, details: details.value.trim(), ...(comment && { comment: comment.id }) });
        box.close();
        toast(t("Thank you. A moderator will look at it."));
      });
    };
    const box = dialog(comment ? t("Report a comment") : t("Report “{name}”", { name: this.item.title }), h("div", { class: "dialog-body" }, h("form", { onsubmit: send },
      h("fieldset", { class: "choice" }, Object.entries(reasons).map(([id, text], i) => h("label", {}, h("input", { type: "radio", name: "reason", value: id, required: true, checked: i === 0 }), h("span", {}, text)))),
      h("label", { class: "field" }, h("span", {}, t("What should the moderators know?")), details),
      h("div", { class: "row end" }, h("button", { class: "button main" }, t("Send the report"))))), { size: "small", close: t("Close") });
  }

  // --- offering something ---

  write(item) {
    if (this.person.muted) return toast(t("You are muted in the marketplace."), { bad: true });
    this.sound.pause();
    this.turn += 1;
    this.item = this.drawn = null;
    this.offer = new Offer(this.app, item, {
      done: (id) => this.open(id),
      left: () => (item || this.offer.id ? this.open(this.offer.id ?? item.id) : this.go({})),
    });
    this.drawSide();
    this.page.scrollTop = 0;
    return fill(this.page, this.offer.el);
  }

  save() {
    if (this.offer) this.offer.keep();
  }
}
