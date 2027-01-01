// The 3D studio: the scene, ready-made things to put in it, clips and keyframes, and every tool as a form.

import { get, post, tool } from "../api.js";
import { blenderHelp } from "../blender.js";
import { confirm, fill, h, icon, toast } from "../dom.js";
import { formFor } from "../fields.js";
import { language, known, number, plain, t } from "../i18n.js";
import { deal } from "../motion.js";
import { exportMenu, measure, projectMenu } from "../project.js";
import { StageView, WAYS } from "../stage.js";
import { Keys } from "./keys.js";

const PARTS = [["scene", "cube", "Scene"], ["create", "plus", "Create"], ["animate", "key", "Animate"], ["tools", "gear", "All tools"]];
const GROUPS = { modeling: "Modelling", materials: "Materials", uv: "UV maps", animation: "Animation", world: "Nature and maps", media: "Sounds and pictures", rendering: "Pictures of the scene",
  qc: "Quality", inspection: "Looking closely", export: "Export", project: "Project", jobs: "Long tasks", system: "System", meta: "Help for agents" };
const MAKE = [
  ["Start a game", "forge_create_game_starter", "game", ["theme", "title", "seed"]],
  ["Maps for games", "forge_create_game_map", "game", ["theme", "title", "zones", "places", "slots", "size", "density", "seed", "name", "replace"]],
  ["Characters", "forge_create_character", "kind", ["name", "style", "height", "build", "head_scale", "hair", "horns", "colors", "location"]],
  ["Creatures", "forge_create_creature", "kind", ["name", "height", "hue", "saturation", "brightness", "location"]],
  ["Ready-made things", "forge_create_prop", "kind", ["color", "height", "seed", "rotation_deg", "location"]],
  ["Block props", "forge_create_block_prop", "kind", ["height", "hue", "saturation", "brightness", "rotation_deg", "location"]],
  ["Whole maps", "forge_create_map", "kind", ["size", "density", "seed", "name"]],
  ["Land", "forge_create_terrain", "kind", ["size", "height", "detail", "water", "seed", "name"]],
  ["Shapes", "forge_create_3d_object", "primitive", ["name", "color", "dimensions", "text", "segments", "roughness", "metallic", "smooth", "location"]],
];
// The name of each kind of game, what it is, and what its places and slots are.
const GAMES = {
  steal: ["Steal a …", "Creatures come along a belt, everybody has a base, and others break in to steal them.", "Bases", "Pedestals in each base"],
  simulator: ["Simulator", "A start with shops, and lands behind gates that open one after the other.", "Zones", "Things to break in each zone"],
  tycoon: ["Tycoon", "Everybody builds a factory with droppers, a belt and pads to buy at.", "Plots", "Things to buy on each plot"],
  obby: ["Obby", "Stages of jumps over the sky, each with another obstacle and a checkpoint.", "Stages", "Jumps in each stage"],
  arena: ["Arena", "Two castles, three lanes and zones to capture, the same for both teams.", "Zones to capture", "Hiding places of each team"],
  lane: ["Speed run", "A long run through one land after another, between cliffs, with flags and studs.", "Zones", "Spots in each zone"],
};
// What a ready game holds, under its picture.
const STARTERS = {
  tycoon: "The whole game, ready to play: saved progress, a shop, rebirth, money while away and a board of the best.",
  obby: "The whole game, ready to play: ten stages with checkpoints, saved progress, coins, trails, skipping and boards of the best times.",
};
// Tools whose answer is for one kind of game, so their choices show its picture.
const PICTURED = new Set(["forge_create_game_map", "forge_create_game_starter"]);
const view = (game) => h("img", { src: `/static/maps/${game}.webp`, alt: "", width: "560", height: "350", loading: "lazy", draggable: "false" });
const SELF_PLACED = new Set(["forge_create_game_map", "forge_create_game_starter", "forge_create_map", "forge_create_terrain"]);

export class Area {
  constructor(app, root) {
    this.app = app;
    this.part = "scene";
    root.className = "studio";
    root.append(
      this.top = h("header", { class: "studio-top" }),
      h("nav", { class: "studio-parts", "aria-label": t("Panels") }, PARTS.map(([name, picture, title]) => h("button", { "data-part": name, onclick: () => this.open(name) }, icon(picture), t(title)))),
      this.side = h("div", { class: "studio-side" }),
      this.stage = h("div", { class: "stage", id: "stage" },
        this.canvas = h("canvas", { id: "view", tabindex: "0", "aria-label": t("3D view of the scene") }),
        this.joints = h("div", { class: "joints" }),
        this.chip = h("div", { class: "chip-name", hidden: true }),
        this.note = h("div", { class: "stage-note", hidden: true }),
        this.bar = h("div", { class: "view-tools", hidden: true })),
      this.under = h("div", { class: "timeline", hidden: true }));
    try {
      this.view = new StageView(this.canvas, {
        pick: (name) => this.pick(name), move: () => this.viewMoved(), time: (at) => this.keys.passed(at),
        moved: (name, place) => this.moved(name, place), posed: (bone, pose) => this.keys.posed(bone, pose),
      });
    } catch (error) {
      console.error(error);
    }
    this.keys = new Keys(this);
    this.canvas.addEventListener("keydown", (event) => this.key(event));
    this.drawBar();
    this.open("scene");
    this.drawAll();
  }

  get scene() {
    return this.app.state.stage;
  }

  show() {
    this.view?.resize();
  }

  take(event) {
    if (event.kind === "stage") this.drawAll();
    else if (event.kind === "run") this.drawTop();
    else if (event.kind === "blender_setup") this.drawNote();
  }

  /** Run a tool that changes the scene, and look at what it made. */
  async run(name, args, done) {
    const button = document.activeElement?.closest?.("button");
    if (button) button.disabled = true;
    const result = await this.app.attempt(() => tool(name, args));
    if (button) button.disabled = false;
    if (result && done) done(result);
    return result;
  }

  // --- drawing ---

  drawAll() {
    this.drawTop();
    this.drawNote();
    this.bar.hidden = !this.scene.has_model;
    if (this.scene.blender === "ready" && this.view) {
      this.app.attempt(async () => {
        await this.view.show(this.scene);
        if (this.wanted && this.scene.objects.some((o) => o.name === this.wanted)) {
          this.pick(this.wanted);
          this.wanted = null;
        }
        this.keys.renewed();
        this.viewMoved();
      });
    }
    if (this.part === "scene" || this.part === "animate") this.drawSide();
  }

  drawTop() {
    const { project, unsaved, objects, totals, blender } = this.scene;
    const count = t(objects.length === 1 ? "1 object" : "{n} objects", { n: objects.length });
    const faces = totals.tris ? `, ${t("{n} triangles", { n: number(totals.tris) })}` : "";
    fill(this.top,
      h("div", { class: "menu-holder" }, h("button", { class: "quiet project-name", "aria-haspopup": "true", "aria-expanded": "false", onclick: (e) => projectMenu(this.app, e.currentTarget) },
        h("b", {}, project?.name ?? t("No project")), icon("down"))),
      project ? h("p", { class: "project-state dim" }, blender === "ready" ? [count, faces, unsaved && `. ${t("Not saved yet")}`] : t("Blender stopped")) : "",
      h("div", { class: "push" }),
      project && h("button", { class: "quiet", title: t("Undo the last change"), onclick: () => this.run("forge_undo", {}, () => toast(t("The last change is undone"))) }, icon("undo"), h("span", { class: "words" }, t("Undo"))) || "",
      objects.length ? h("div", { class: "menu-holder" }, h("button", { class: "button", "aria-haspopup": "true", "aria-expanded": "false", onclick: (e) => exportMenu(this.app, e.currentTarget) }, t("Export"), icon("down"))) : "");
  }

  drawBar() {
    const go = (way) => () => this.view?.frame(null, WAYS[way]);
    const flip = (name, label, change) => h("button", { class: "quiet square", title: label, "aria-label": label, "aria-pressed": "false", onclick: (e) => {
      const on = e.currentTarget.getAttribute("aria-pressed") !== "true";
      e.currentTarget.setAttribute("aria-pressed", String(on));
      change(on);
    } }, icon(name));
    this.hands = Object.entries({ translate: [t("Move (G)"), "move"], rotate: [t("Turn (R)"), "loop"], scale: [t("Scale (S)"), "grow"] }).map(([how, [label, picture]]) =>
      h("button", { class: "quiet square", "data-how": how, title: label, "aria-label": label, "aria-pressed": "false", onclick: () => this.hold(this.view.how === how ? null : how) }, icon(picture)));
    const all = t("Show everything");
    this.bar.append(...this.hands, h("hr"),
      h("button", { class: "quiet square", title: all, "aria-label": all, onclick: go("corner") }, icon("frame")),
      h("button", { class: "quiet", onclick: go("front") }, t("Front")), h("button", { class: "quiet", onclick: go("side") }, t("Side")), h("button", { class: "quiet", onclick: go("top") }, t("Top")),
      flip("wire", t("Edges"), (on) => this.view?.setWire(on)), flip("turn", t("Turn slowly"), (on) => this.view?.turn(on)));
  }

  drawNote() {
    const { blender, problem, has_model: hasModel, project, objects } = this.scene;
    let content = null;
    if (blender === "missing" || (blender === "failed" && problem.code !== "BLENDER_NOT_FOUND")) {
      const path = h("input", { type: "text", "aria-label": t("Where Blender is"), placeholder: "C:\\Program Files\\Blender Foundation\\Blender 5.0\\blender.exe" });
      const { phase } = this.app.state.blender_setup;
      content = [
        h("h2", {}, blender === "missing" ? t("Blender is needed") : t("Blender did not start")),
        h("p", {}, blender === "missing" ? t("Forge Studio builds everything in Blender, which is free.") : t(problem.message)),
        blender === "missing" && blenderHelp(this.app),
        h("form", { onsubmit: (e) => { e.preventDefault(); this.app.attempt(() => post("/api/blender", { path: path.value.trim() || null })); } }, path, h("button", { class: "button" }, t("Look again"))),
      ].filter(Boolean);
      if (phase === "downloading" || phase === "unpacking") content.pop(); // no other choice now
    } else if (blender === "starting") content = [h("p", {}, t("Starting Blender…"))];
    else if (problem) content = [h("h2", {}, t(problem.message)), h("p", {}, t(problem.hint ?? ""))];
    else if (!objects.length) {
      content = [h("h2", {}, project ? t("The scene is empty") : t("Start with something")), h("p", {}, t("Put something ready-made in the scene, or ask the agents for it.")),
        h("div", { class: "row" }, h("button", { class: "button", onclick: () => this.open("create") }, icon("plus"), t("Create something")))];
    }
    this.note.hidden = !content || hasModel;
    if (content) fill(this.note, ...content);
  }

  // --- the side panel ---

  open(part) {
    this.part = part;
    this.making = null;
    for (const button of this.side.parentElement.querySelectorAll("[data-part]")) button.setAttribute("aria-current", String(button.dataset.part === part));
    this.drawSide();
    deal(this.side.querySelectorAll(".world, .chip"), { each: 22 });
  }

  drawSide() {
    const scroll = this.side.scrollTop;
    const listed = new Set([...this.side.querySelectorAll(".objects button")].map((el) => el.title));
    fill(this.side, ...[this[`draw_${this.part}`]()].flat(2).filter(Boolean));
    this.side.scrollTop = scroll;
    if (listed.size) deal([...this.side.querySelectorAll(".objects button")].filter((el) => !listed.has(el.title))); // what an agent has just made
  }

  draw_scene() {
    const { objects } = this.scene;
    const chosen = this.view?.selected;
    if (!objects.length) return h("p", { class: "dim pad" }, t("What you make is listed here."));
    return [
      h("div", { class: "objects", role: "group", "aria-label": t("Objects") }, objects.map((o) => h("button", { "aria-pressed": String(o.name === chosen), title: o.name,
        onclick: () => { this.pick(o.name); this.view?.frame(o.name); } }, h("span", {}, o.name), h("span", { class: "size" }, measure(o.dimensions_m))))),
      chosen && h("div", { class: "selected" }, h("b", {}, chosen), h("div", { class: "row" },
        h("button", { class: "button", onclick: () => this.mention(chosen) }, t("Mention")),
        h("button", { class: "button", onclick: () => this.copy() }, t("Duplicate")),
        h("button", { class: "button", onclick: () => this.remove() }, t("Delete"))),
      this.paint(chosen)),
    ];
  }

  /** A simple colour for the chosen object. */
  paint(name) {
    const colour = h("input", { type: "color", value: "#c98f5a", "aria-label": t("Colour") });
    const rough = h("select", { "aria-label": t("Surface") }, [["0.85", t("Matte")], ["0.5", t("Satin")], ["0.15", t("Shiny")], ["metal", t("Metal")]].map(([v, words]) => h("option", { value: v }, words)));
    return h("form", { class: "paint", onsubmit: async (e) => {
      e.preventDefault();
      const metal = rough.value === "metal";
      const material = `${name} ${colour.value}`.slice(0, 60);
      const made = await this.run("forge_create_pbr_material", { name: material, base_color: colour.value, roughness: metal ? 0.3 : Number(rough.value), metallic: metal ? 1 : 0 });
      if (made) this.run("forge_apply_material", { objects: [name], material: made.data.material?.name ?? made.data.name ?? material });
    } }, colour, rough, h("button", { class: "button" }, t("Paint")));
  }

  draw_create() {
    if (this.making) return this.drawMaking();
    if (!this.tools) {
      this.load();
      return h("span", { class: "spin" });
    }
    return MAKE.map(([title, name, kind]) => {
      const { schema } = this.tools.find((x) => x.name === name);
      const spec = schema.properties[kind];
      const all = spec.enum ?? (spec.const ? [spec.const] : schema.$defs[spec.$ref.split("/").at(-1)].enum);
      const start = (v) => ({ onclick: () => { this.making = { name, title, kind, value: v }; this.drawSide(); this.side.scrollTop = 0; this.side.querySelector("button.main").focus({ preventScroll: true }); } });
      const choices = PICTURED.has(name)
        ? h("div", { class: "worlds" }, all.map((v) => h("button", { class: "world", title: t(GAMES[v][1]), ...start(v) }, view(v), h("b", {}, t(GAMES[v][0])))))
        : h("div", { class: "chips" }, all.map((v) => h("button", { class: "chip", ...start(v) }, plain(v))));
      return h("section", {}, h("h3", {}, t(title)), choices);
    });
  }

  drawMaking() {
    const { name, kind, value } = this.making;
    const { schema } = this.tools.find((x) => x.name === name);
    let only = MAKE.find((m) => m[1] === name)[3];
    if (name === "forge_create_character") only = only.filter((f) => (value === "humanoid" ? f !== "horns" : f !== "hair"));
    if (name === "forge_create_3d_object") only = only.filter((f) => (f !== "text" || value === "text"));
    const game = name === "forge_create_game_map";
    const starter = name === "forge_create_game_starter";
    if (game && !["simulator", "lane"].includes(value)) only = only.filter((f) => f !== "zones");
    const titles = game ? { zones: t("Land of each zone"), places: t(GAMES[value][2]), slots: t(GAMES[value][3]), seed: t("Variation"), replace: t("Replace the map of this name") }
      : starter ? { seed: t("Variation") } : {};
    const form = formFor(schema, { only, objects: [], titles,
      start: { [kind]: value, ...(value === "text" ? { text: "Forge" } : {}), ...(game ? { language, replace: true } : {}), ...(starter ? { language } : {}), ...(value === "lane" ? { theme: "meadow" } : {}) } });
    const out = h("div", { class: "answer", role: "status" });
    return [h("button", { class: "quiet back", onclick: () => { this.making = null; this.drawSide(); } }, icon("undo"), t("All things")),
      h("form", { class: "make", onsubmit: (e) => {
        e.preventDefault();
        const args = form.read();
        if (!SELF_PLACED.has(name) && !args.location) args.location = this.freePlace();
        this.run(name, args, (made) => {
          if (game) return fill(out, ...this.mapMade(made));
          if (starter) return fill(out, ...this.starterMade(made));
          this.wanted = made.data.object?.name ?? made.data.objects?.[0]?.name ?? null;
          this.pickWanted();
        });
      } }, PICTURED.has(name) && h("div", { class: "world-view" }, view(value)), h("h3", {}, PICTURED.has(name) ? t(GAMES[value][0]) : plain(value)),
      PICTURED.has(name) && h("p", { class: "dim" }, t(starter ? STARTERS[value] : GAMES[value][1])), form.el, h("button", { class: "button main" }, t("Create"))), out];
  }

  mapMade({ data, artifacts }) {
    return [h("p", {}, t("The map is ready: {wide} × {deep} studs and {n} parts in Roblox. The first file is a model, the second one a place to try it in.",
      { wide: number(data.size_studs[0]), deep: number(data.size_studs[1]), n: number(data.roblox_parts) })),
      ...artifacts.filter((a) => a.path).map((a) => h("button", { type: "button", class: "button", title: a.path, onclick: () => this.app.reveal(a.path) }, t("Show file"))),
      h("button", { type: "button", class: "button", onclick: () => this.app.go("roblox") }, icon("map"), t("Open in Roblox"))];
  }

  starterMade({ data }) {
    return [h("p", {}, t("Your game is ready: {n} files. Open the place file in Roblox Studio and press Play. Prices and texts are in src/shared.", { n: number(data.files) })),
      h("button", { type: "button", class: "button", title: data.place_file, onclick: () => this.app.reveal(data.place_file) }, t("Show file"))];
  }

  pickWanted() {
    if (this.wanted && this.view?.names.has(this.wanted)) {
      this.pick(this.wanted);
      this.wanted = null;
    }
  }

  /** Beside what is there already. */
  freePlace() {
    const { bounds, objects } = this.scene;
    if (!bounds || !objects.length) return [0, 0, 0];
    const wide = bounds.max[0] - bounds.min[0];
    return wide > 15 ? [0, 0, 0] : [Number((bounds.max[0] + Math.max(wide * 0.15, 0.5) + 0.5).toFixed(2)), 0, 0];
  }

  draw_animate() {
    return this.keys.drawSide();
  }

  draw_tools() {
    if (this.using) return this.drawUsing();
    if (!this.tools) {
      this.load();
      return h("span", { class: "spin" });
    }
    const list = h("div", { class: "tool-list" });
    const only = (words) => fill(list, ...Object.entries(GROUPS).map(([group, title]) => {
      const found = this.tools.filter((x) => x.group === group && `${x.title} ${t(x.title)} ${x.name}`.toLowerCase().includes(words));
      return found.length ? h("details", { open: Boolean(words) }, h("summary", {}, t(title), h("span", { class: "size" }, String(found.length))), found.map((x) =>
        h("button", { title: x.name, onclick: () => { this.using = { tool: x }; this.drawSide(); } }, t(x.title)))) : null;
    }).filter(Boolean));
    only("");
    return [h("input", { type: "search", placeholder: t("Search {n} tools", { n: this.tools.length }), "aria-label": t("Search the tools"), oninput: (e) => only(e.target.value.trim().toLowerCase()) }), list];
  }

  drawUsing() {
    const { tool: about } = this.using;
    const chosen = this.view?.selected;
    const first = {};
    for (const name of Object.keys(about.schema.properties ?? {})) {
      if (chosen && ["target", "object"].includes(name)) first[name] = chosen;
      if (chosen && ["objects", "names"].includes(name)) first[name] = [chosen];
    }
    const form = formFor(about.schema, { objects: this.scene.objects.map((o) => o.name), start: first, about: true });
    const words = known(about.what);
    return [h("button", { class: "quiet back", onclick: () => { this.using = null; this.drawSide(); } }, icon("undo"), t("All tools")),
      h("form", { class: "make", onsubmit: async (e) => {
        e.preventDefault();
        if (about.risk === "destructive" && !await confirm(t(about.title), t("This deletes something. Undo can bring back most things."), { go: t("Go on"), keep: t("Keep it"), close: t("Close") })) return;
        const answer = await this.run(about.name, form.read());
        if (!answer || this.using?.tool !== about) return;
        fill(this.out, h("p", {}, answer.summary), ...(answer.warnings ?? []).map((w) => h("p", { class: "dim" }, w)),
          ...(answer.artifacts ?? []).filter((a) => a.path).map((a) => h("button", { type: "button", class: "button", onclick: () => this.app.reveal(a.path) }, t("Show file"))),
          h("details", {}, h("summary", {}, t("Everything it answered")), h("pre", {}, JSON.stringify(answer.data, null, 2))));
      } }, h("h3", {}, t(about.title)), words && h("p", { class: "dim" }, words), form.el, h("button", { class: "button main" }, t("Run"))),
      this.out = h("div", { class: "answer", role: "status" })];
  }

  async load() {
    const found = await this.app.attempt(() => get("/api/tools"));
    if (!found) return;
    this.tools = found.tools.sort((a, b) => t(a.title).localeCompare(t(b.title), language));
    this.drawSide();
  }

  // --- objects ---

  pick(name) {
    this.view?.select(name);
    const object = this.scene.objects.find((o) => o.name === name);
    if (object) fill(this.chip, h("b", {}, name), h("span", { class: "size" }, measure(object.dimensions_m)), h("button", { class: "quiet", onclick: () => this.mention(name) }, t("Mention")));
    if (this.part !== "create") this.drawSide();
    this.viewMoved();
  }

  mention(name) {
    this.app.talk = true;
    this.app.lay();
    this.app.composer.insert(`“${name}”`);
  }

  hold(how) {
    if (how && this.keys.edit && this.keys.rig && !this.keys.bone) return void toast(t("Choose a joint first."));
    this.view?.hold(how, this.keys.bone);
    for (const button of this.hands) button.setAttribute("aria-pressed", String(button.dataset.how === how));
    if (how && !this.view.selected && !this.keys.bone) toast(t("Click an object first."));
    this.viewMoved();
  }

  moved(name, place) {
    if (this.keys.edit) return this.keys.placed(place);
    return this.run("forge_transform_object", { names: [name], ...place });
  }

  copy() {
    const name = this.view?.selected;
    const object = this.scene.objects.find((o) => o.name === name);
    if (object) this.run("forge_duplicate_object", { names: [name], offset: [Number(((object.dimensions_m?.[0] ?? 1) * 1.2 + 0.05).toFixed(3)), 0, 0] });
  }

  remove() {
    const name = this.view?.selected;
    if (name) this.run("forge_delete_object", { names: [name] }, () => toast(t("Deleted “{name}”", { name }), { action: h("button", { class: "button", onclick: () => this.run("forge_undo", {}) }, t("Undo")) }));
  }

  /** The keys that people know from Blender. */
  key(event) {
    if (event.ctrlKey || event.metaKey || event.altKey) {
      if (event.key === "z" && !event.altKey) { event.preventDefault(); this.run("forge_undo", {}); }
      return;
    }
    const does = { g: () => this.hold("translate"), r: () => this.hold("rotate"), s: () => this.hold("scale"), Escape: () => (this.view.how ? this.hold(null) : this.pick(null)),
      1: () => this.view.frame(null, WAYS.front), 3: () => this.view.frame(null, WAYS.side), 7: () => this.view.frame(null, WAYS.top), Home: () => this.view.frame(null, WAYS.corner), ".": () => this.view.frame(this.view.selected),
      " ": () => this.keys.toggle(), i: () => this.keys.addKey(), D: () => this.copy(),
      Delete: () => (this.keys.edit ? this.keys.dropKey() : this.remove()), x: () => (this.keys.edit ? this.keys.dropKey() : this.remove()) }[event.key];
    if (!does || !this.view) return;
    event.preventDefault();
    does();
  }

  viewMoved() {
    const at = this.keys.edit ? null : this.view?.anchor();
    this.chip.hidden = !at;
    if (at) {
      const room = this.stage.clientWidth;
      const x = Math.max(8, Math.min(at[0] - this.chip.offsetWidth / 2, room - this.chip.offsetWidth - 8));
      this.chip.style.transform = `translate(${x}px, ${Math.max(8, at[1] - this.chip.offsetHeight - 14)}px)`;
    }
    this.keys?.drawJoints();
  }
}

