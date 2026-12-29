// Files of the conversation: chosen, dropped or pasted for the next message, and those already sent.

import { call, get, post, tool } from "./api.js";
import { byId, dialog, fill, h, icon, toast } from "./dom.js";
import { number, t } from "./i18n.js";

const MOST = 60; // as the server allows
const MB = 2 ** 20;
const MOST_BYTES = 200 * MB;
const HIDDEN = /(^|\/)(\.|node_modules\/|__pycache__\/|Thumbs\.db$)/; // what nobody means by "this folder"
const PICTURES = /\.(png|jpe?g|webp|gif|bmp)$/i;
const ICONS = { picture: "picture", video: "film", sound: "wave", text: "file", model: "cube", roblox: "cube", other: "file" };
const LINGER_MS = 400; // Firefox tells of a dragged file only every 350 ms

export const sizeOf = (bytes) => (bytes < MB / 10 ? `${number(Math.ceil(bytes / 1024))} KB` : `${number(bytes / MB, 1)} MB`);
const short = (name) => name.split("/").at(-1);

export class Files {
  constructor(app) {
    this.app = app;
    this.list = []; // {name, file, url, sent, going}
    this.row = h("ul", { class: "attached", "aria-label": t("Attached files") });
    this.listen();
  }

  // --- taking them in ---

  choose(folder) {
    // Kept, because a browser may forget a field that is nowhere in the page.
    this.field = h("input", { type: "file", multiple: true, webkitdirectory: folder, onchange: () => {
      this.add([...this.field.files].map((file) => ({ file, name: file.webkitRelativePath || file.name })));
    } });
    this.field.click();
  }

  add(found) {
    const wanted = found.filter(({ name }) => !HIDDEN.test(name));
    const good = wanted.filter(({ file }) => file.size > 0 && file.size <= MOST_BYTES);
    const room = MOST - this.list.length;
    for (const { name, file } of good.slice(0, room)) {
      this.list.push({ name, file, url: PICTURES.test(name) ? URL.createObjectURL(file) : null });
    }
    if (good.length < wanted.length) toast(t("Empty files and files over 200 MB were left out."), { bad: true });
    if (good.length > room) toast(t("A message can have {n} files at most.", { n: MOST }), { bad: true });
    this.draw();
    byId("write")?.focus();
  }

  listen() {
    const zone = h("div", { class: "dropzone", hidden: true }, icon("file"), h("b", {}, t("Let go to attach")), h("span", {}, t("Pictures, videos, sounds, texts, 3D and Roblox files")));
    byId("talk").append(zone);
    let timer = 0;
    const holds = (event) => event.dataTransfer?.types.includes("Files") && !event.defaultPrevented;
    // The conversation can be hidden beside an area, and a dialog can cover it.
    const open = () => byId("composer").offsetParent && !document.querySelector("dialog[open]");
    addEventListener("dragover", (event) => {
      if (!holds(event)) return;
      event.preventDefault(); // else the window would show the file in place of the app
      event.dataTransfer.dropEffect = open() ? "copy" : "none";
      zone.hidden = !open();
      clearTimeout(timer);
      timer = setTimeout(() => { zone.hidden = true; }, LINGER_MS);
    });
    addEventListener("drop", async (event) => {
      if (!holds(event)) return;
      event.preventDefault();
      zone.hidden = true;
      if (open()) this.add(await dropped(event.dataTransfer));
    });
    addEventListener("paste", (event) => {
      const files = [...(event.clipboardData?.files ?? [])];
      // A text editor puts a picture of the text beside the text; the text is what was meant.
      if (event.target.id !== "write" || !files.length || event.clipboardData.types.includes("text/plain")) return;
      event.preventDefault();
      this.add(files.map((file) => ({ file, name: file.name })));
    });
  }

  remove(one) {
    if (one.url) URL.revokeObjectURL(one.url);
    this.list = this.list.filter((o) => o !== one);
    this.draw();
    byId("write")?.focus();
  }

  /** What the next message takes along. It stays in sight until it has arrived. */
  take() {
    const mine = this.list.filter((one) => !one.going);
    for (const one of mine) one.going = true;
    if (mine.length) this.draw();
    return mine;
  }

  /** They arrived. */
  sent(mine) {
    for (const one of mine) if (one.url) URL.revokeObjectURL(one.url);
    this.list = this.list.filter((one) => !mine.includes(one));
    this.draw();
  }

  /** The message could not be sent: they wait for the next try. */
  keep(mine) {
    for (const one of mine) one.going = false;
    this.draw();
  }

  draw() {
    this.app.composer?.grow(); // files alone can be sent too
    this.row.setAttribute("aria-label", t("Attached files"));
    fill(this.row, this.list.map((one) => h("li", { title: one.name }, one.url ? h("img", { src: one.url, alt: "" }) : icon("file"),
      h("span", {}, short(one.name)), h("small", {}, sizeOf(one.file.size)),
      one.busy ? h("i", { class: "spin" }) : !one.going && h("button", { class: "quiet small-square", title: t("Take away"), "aria-label": t("Take “{name}” away", { name: short(one.name) }), onclick: () => this.remove(one) }, icon("close")))));
  }

  // --- sending them ---

  /** Copy them into the conversation. Resolves with the names that they have there. */
  async send(conversation, mine) {
    const names = [];
    for (const one of mine) {
      if (one.sent?.conversation !== conversation) { // else it arrived before something else failed
        one.busy = true;
        this.draw();
        try {
          const part = await call("POST", `/api/conversations/${conversation}/files?name=${encodeURIComponent(one.name)}`, one.file);
          one.sent = { conversation, name: part.name };
        } finally {
          one.busy = false;
          this.draw();
        }
      }
      names.push(one.sent.name);
    }
    return names;
  }
}

/** What was let go, with everything inside of folders. */
export async function dropped(transfer) {
  const entries = [...transfer.items].map((item) => item.webkitGetAsEntry?.()).filter(Boolean);
  if (!entries.length) return [...transfer.files].map((file) => ({ file, name: file.name }));
  const found = [];
  const read = async (entry) => {
    const name = entry.fullPath.replace(/^\//, "");
    if (HIDDEN.test(entry.isDirectory ? `${name}/` : name) || found.length > MOST) return;
    if (entry.isFile) return void found.push({ name, file: await new Promise((yes, no) => { entry.file(yes, no); }) });
    const reader = entry.createReader();
    for (;;) { // it gives at most a hundred at a time
      const some = await new Promise((yes, no) => { reader.readEntries(yes, no); });
      if (!some.length) return;
      for (const inner of some) await read(inner);
    }
  };
  for (const entry of entries) await read(entry);
  return found;
}

// --- those already sent ---

const address = (conversation, kind, part) => `/api/conversations/${conversation}/files/${kind}/${part.name.split("/").map(encodeURIComponent).join("/")}`;

function inWords({ sort, facts, size }) {
  const words = {
    picture: () => `${facts.width} × ${facts.height}`,
    video: () => t("Video"),
    sound: () => (facts.seconds ? `${number(facts.seconds, 1)} s` : t("Sound")),
    text: () => t("{n} lines", { n: number(facts.lines) }),
    model: () => t("3D model"),
    roblox: () => t("{n} instances, {m} scripts", { n: number(facts.instances), m: number(facts.scripts) }),
    other: () => t("The agents cannot read it"),
  }[sort]();
  return `${words}, ${sizeOf(size)}`;
}

export function tiles(app, conversation, parts) {
  if (!parts.length) return null;
  return h("div", { class: "tiles" }, parts.map((part) => {
    const tile = h("button", { class: part.sort === "picture" ? "tile shot" : "tile", title: part.name, "aria-label": t("Open “{name}”", { name: short(part.name) }), onclick: () => look(app, conversation, part) });
    const plain = () => fill(tile, icon(ICONS[part.sort]), h("span", {}, h("b", {}, short(part.name)), h("small", {}, inWords(part))));
    if (part.sort !== "picture") plain();
    else tile.append(h("img", { src: address(conversation, "picture", part), alt: part.name, loading: "lazy", onerror: () => { tile.className = "tile"; plain(); } }));
    return tile;
  }));
}

/** One file, large, with where it is. */
function look(app, conversation, part) {
  return app.attempt(async () => {
    const { path, text, cut, opens } = await get(address(conversation, "about", part));
    const show = (how) => () => app.attempt(() => post(`/api/conversations/${conversation}/files/show`, { name: part.name, how }));
    const src = address(conversation, "play", part);
    const body = part.sort === "picture" ? h("img", { src: address(conversation, "picture", part), alt: part.name })
      : part.sort === "video" ? h("video", { controls: true, src, preload: "metadata" })
        : part.sort === "sound" ? h("audio", { controls: true, src, preload: "metadata" })
          : text !== null ? h("pre", { tabindex: "0" }, text, cut && `\n${t("[There is more in the file.]")}`)
            : h("p", {}, part.sort === "model" ? t("Bring it into the scene to see it. The agents can do that too.") : t("The agents only know its name and size. Pictures, videos, sounds, texts, 3D and Roblox files are what they can look at."));
    const bring = () => app.attempt(async () => {
      box.close();
      const { warnings } = await tool("forge_import_model", { path });
      app.go("studio");
      toast(t("“{name}” is in the scene", { name: short(part.name) }), { hint: warnings?.[0] });
    });
    const box = dialog(short(part.name), [
      h("div", { class: "file-view" }, body),
      h("div", { class: "file-foot" }, h("p", { class: "dim" }, inWords(part), h("br"), h("span", { class: "where" }, path)),
        h("button", { class: "button", onclick: show("folder") }, icon("folder"), t("Show in folder")),
        opens && h("button", { class: "button", onclick: show("program") }, t("Open with its program")),
        part.sort === "model" && h("button", { class: "button main", onclick: bring }, t("Put it into the scene"))),
    ], { size: "file-dialog", close: t("Close") });
  });
}
