// Shots of the scene with a moving camera, and films put together from shots, pictures, titles, words and music.

import { banner } from "../banners.js";
import { get, tool } from "../api.js";
import { Camera, anyPicture } from "../camera.js";
import { fill, h, icon, slider, toast, toggleMenu } from "../dom.js";
import { number, plain, t } from "../i18n.js";
import { Library, addressOf, seconds } from "../library.js";

const SHAPES = { wide: [16, 9], vertical: [9, 16], square: [1, 1] };
const QUALITY = [["draft", "Draft, 180"], ["normal", "Normal, 360"], ["high", "High, 720"], ["full", "Full, 1080"]];
const FRAME_S = { draft: 0.7, normal: 2.7, high: 10, full: 20 }; // measured on four processor cores
const MOVE_ICONS = { still: "frame", orbit: "loop", push_in: "plus", pull_out: "grow", slide: "move", rise: "send", flyover: "out", follow: "pen", shake: "bolt" };

export class Area {
  constructor(app, root) {
    this.app = app;
    this.kind = "shot";
    this.shot = { move: "orbit", seconds: 3, shape: "wide", quality: "draft", clips: [] };
    this.film = { shape: "wide", quality: "normal", scenes: [], music: "", volume: 0.8 };
    this.chosen = null;
    this.media = [];
    this.names = [];
    this.camera = new Camera(app, { look: "studio", floor: true, size: () => { const [w, hgt] = SHAPES[this.shot.shape]; const k = 400 / Math.max(w, hgt); return [Math.round(w * k), Math.round(hgt * k)]; }, more: () => (this.shot.clips.length ? { clip: this.shot.clips[0] } : {}) });
    root.className = "maker interface video";
    this.library = new Library(app, ["video"], { use: (file) => this.play(file), line: (file) => seconds(file.info.seconds ?? 0) });
    root.append(
      h("div", { class: "maker-side" }, banner("video", t("Videos")),
        h("div", { class: "switcher", role: "tablist" }, [["shot", t("Shot")], ["film", t("Film")]].map(([kind, words]) => h("button", { role: "tab", "data-kind": kind, onclick: () => this.turn(kind) }, words))),
        this.side = h("div", { class: "side-parts" }), this.library.el),
      h("div", { class: "maker-main" },
        this.easel = h("div", { class: "easel" }), this.strip = h("div", { class: "film-strip", hidden: true }),
        this.bar = h("div", { class: "maker-bar" }), this.knobs = h("div", { class: "knobs" })));
    app.attempt(async () => {
      this.choices = await get("/api/media/choices");
      await this.refresh();
      this.turn(this.kind);
    });
  }

  take(event) {
    if (event.kind === "media") this.refresh();
    else if (event.kind === "progress" && this.going && ["forge_render_video", "forge_edit_video"].includes(event.tool)) {
      this.meter.style.setProperty("--part", `${event.part * 100}%`);
      this.meter.setAttribute("aria-valuenow", String(Math.round(event.part * 100)));
      this.saying.textContent = `${Math.round(event.part * 100)}%`;
    } else if (event.kind === "stage") {
      if (event.project?.slug !== this.slug) {
        this.slug = event.project?.slug;
        this.refresh();
      }
      if (this.kind === "shot" && !this.easel.hidden && this.app.area === "video") this.camera.change({});
    }
  }

  show() {
    if (this.choices && this.kind === "shot" && !this.playing) this.camera.see();
  }

  hide() {
    this.easel.querySelector("video")?.pause();
  }

  save() {
    this.go();
  }

  async refresh() {
    this.library.load();
    const project = this.app.state.stage.project;
    this.media = project ? (await tool("forge_list_media")).data.files : [];
    this.names = project ? (await get("/api/media/pictures")).names : [];
    if (this.kind === "film" && this.choices) this.drawSide();
  }

  turn(kind) {
    this.kind = kind;
    this.playing = null;
    for (const button of this.side.parentElement.querySelectorAll("[data-kind]")) button.setAttribute("aria-selected", String(button.dataset.kind === kind));
    if (!this.choices) return; // it is drawn as soon as they are here
    this.strip.hidden = kind !== "film";
    this.redraw();
    if (kind === "shot") this.camera.see();
  }

  redraw() {
    this.drawSide();
    this.drawEasel();
    this.drawStrip();
    this.drawBar();
    this.drawKnobs();
  }

  // --- the panels ---

  pick(label, now, all, use) {
    return h("label", { class: "field" }, h("span", {}, label), h("select", { onchange: (e) => use(e.target.value) }, all.map(([value, said]) => h("option", { value, selected: value === now }, said))));
  }

  drawSide() {
    const { shot, film, choices } = this;
    const mine = this.kind === "shot" ? shot : film;
    const format = h("section", {},
      this.pick(t("Shape"), mine.shape, Object.keys(SHAPES).map((s) => [s, { wide: t("Wide, for YouTube and game pages"), vertical: t("Vertical, for Shorts and TikTok"), square: t("Square") }[s]]), (shape) => { mine.shape = shape; this.redraw(); if (this.kind === "shot") this.camera.see(); }),
      this.pick(t("Quality"), mine.quality, QUALITY.map(([v, said]) => [v, t(said)]), (quality) => { mine.quality = quality; this.drawBar(); }));
    if (this.kind === "shot") {
      return fill(this.side,
        h("section", {}, h("h3", {}, t("What the camera does")), h("div", { class: "pads" }, choices.moves.map((move) => h("button", { class: "pad tall", "aria-pressed": String(move === shot.move), onclick: () => { shot.move = move; this.redraw(); } }, icon(MOVE_ICONS[move]), h("span", {}, plain(move)))))),
        format);
    }
    const music = this.media.filter((f) => f.kind === "music");
    return fill(this.side,
      h("section", {}, h("h3", {}, t("Add to the film")), h("div", { class: "row" },
        this.adder(t("Shot"), "film", this.media.filter((f) => f.kind === "video").map((f) => f.name), (source) => ({ source, kind: "video" }), t("Make a shot first.")),
        this.adder(t("Picture"), "picture", this.names, (source) => ({ source, kind: "picture", seconds: 3 }), t("The project has no pictures yet.")),
        h("button", { class: "button", onclick: () => this.add({ card: { title: this.app.state.stage.project?.name ?? t("Your game"), subtitle: "" }, seconds: 2.5 }) }, icon("pen"), t("Title")))),
      h("section", {}, h("h3", {}, t("Music")), this.pick(t("Tune"), film.music, [["", t("None")], ...music.map((f) => [f.name, f.name])], (name) => { film.music = name; }),
        music.length === 0 && h("p", { class: "dim" }, t("Tunes that you save under “Sounds and music” are listed here.")),
        slider(t("Volume"), { min: 0, max: 1.5, step: 0.05, value: film.volume, show: (v) => `${Math.round(v * 100)}%`, oninput: (v) => { film.volume = v; } })),
      format);
  }

  adder(words, sign, names, make, empty) {
    const lines = (said) => names.filter((n) => n.toLowerCase().includes(said)).map((name) => h("button", { onclick: () => this.add(make(name)) }, name));
    const button = h("button", { class: "button", "aria-haspopup": "true", "aria-expanded": "false", onclick: (e) => (names.length
      ? toggleMenu(e.currentTarget, lines(""), { find: names.length > 8 && lines, hint: t("Find") })
      : toast(empty)) }, icon(sign), words);
    return h("div", { class: "menu-holder" }, button);
  }

  drawEasel() {
    if (this.playing) {
      return fill(this.easel, h("video", { src: `${addressOf(this.playing)}?${Date.now()}`, controls: true, autoplay: true, loop: true, playsinline: true, "aria-label": this.playing.name }));
    }
    if (this.kind === "shot") return fill(this.easel, this.camera.view);
    const scene = this.film.scenes[this.chosen];
    if (!scene) return fill(this.easel, h("p", { class: "dim easel-hint" }, this.film.scenes.length ? t("Choose a scene to change it, or make the film.") : t("Add shots, pictures and titles. They play from left to right.")));
    return fill(this.easel, h("div", { class: `frame-of ${this.film.shape}` }, this.still(scene), scene.caption && h("p", { class: "said" }, scene.caption)));
  }

  still(scene) {
    if (scene.card) return h("div", { class: "card-of" }, h("b", {}, scene.card.title), scene.card.subtitle && h("span", {}, scene.card.subtitle));
    if (scene.kind === "video") return h("video", { src: addressOf({ kind: "video", name: scene.source }), muted: true, preload: "metadata", playsinline: true });
    return h("img", { src: anyPicture(scene.source), alt: scene.source });
  }

  drawStrip() {
    fill(this.strip, this.film.scenes.map((scene, i) => h("button", { class: "scene", "aria-pressed": String(i === this.chosen), draggable: "true",
      onclick: () => this.choose(i), ondragstart: (e) => { this.dragged = i; e.dataTransfer.effectAllowed = "move"; }, ondragover: (e) => e.preventDefault(),
      ondrop: (e) => { e.preventDefault(); this.moveScene(this.dragged, i); } }, this.still(scene), h("span", {}, scene.card ? scene.card.title : scene.source), h("span", { class: "size" }, scene.seconds ? seconds(scene.seconds) : seconds(this.lengthOf(scene))))));
  }

  drawBar() {
    const said = this.name?.value;
    const mine = this[this.kind];
    this.name = h("input", { type: "text", maxlength: "60", value: said ?? "", placeholder: this.kind === "shot" ? plain(mine.move) : t("Trailer"), "aria-label": t("Name of the file") });
    let words;
    if (this.kind === "shot") {
      const wait = (mine.seconds * (mine.quality === "draft" ? 12 : 24) * FRAME_S[mine.quality]) / 60;
      words = wait < 1 ? t("Takes under a minute on a computer with 4 cores.") : t("Takes about {n} minutes on a computer with 4 cores.", { n: Math.round(wait) });
    } else words = t("{n} seconds in all", { n: number(this.film.scenes.reduce((sum, s) => sum + (s.seconds ?? this.lengthOf(s)), 0), 1) });
    fill(this.bar, this.playing && h("button", { class: "button", onclick: () => { this.playing = null; this.redraw(); } }, icon("back"), t("Back")),
      this.meter = h("div", { class: "part-done", role: "progressbar", "aria-label": t("How far it is"), "aria-valuemin": "0", "aria-valuemax": "100", hidden: !this.going }), this.saying = h("span", { class: "size", hidden: !this.going }),
      !this.going && h("p", { class: "dim" }, words), h("div", { class: "push" }), this.name,
      h("button", { class: "button main", disabled: Boolean(this.going) || (this.kind === "film" ? !this.film.scenes.length : !this.camera.hasScene), onclick: () => this.go() }, this.kind === "shot" ? t("Film the shot") : t("Make the film")));
  }

  drawKnobs() {
    if (this.kind === "shot") {
      const { shot } = this;
      const { clips = [], objects = [] } = this.app.state.stage;
      return fill(this.knobs,
        h("section", {}, h("h3", {}, t("Time")), slider(t("Length"), { min: 0.5, max: 12, step: 0.5, value: shot.seconds, show: (v) => `${number(v, 1)} s`, oninput: (v) => { shot.seconds = v; this.drawBar(); } }),
          shot.move === "follow" && this.pick(t("Follow"), shot.follow ?? "", [["", t("Choose")], ...objects.map((o) => [o.name, o.name])], (v) => { shot.follow = v || undefined; }),
          clips.length > 0 && h("div", {}, h("p", { class: "field" }, h("span", {}, t("Animations that play"))), clips.map((c) => h("label", { class: "tick" }, h("input", { type: "checkbox", checked: shot.clips.includes(c.name), onchange: (e) => { shot.clips = e.target.checked ? [...shot.clips, c.name] : shot.clips.filter((n) => n !== c.name); this.camera.change({}, 0); } }), h("span", {}, c.name))))),
        this.camera.knobs(this.choices.lights));
    }
    const scene = this.film.scenes[this.chosen];
    if (!scene) return fill(this.knobs, h("section", {}, h("h3", {}, t("A trailer that is watched to the end")), h("ul", { class: "advice" }, [t("Show the game in the first two seconds, not the logo."), t("2 to 4 seconds for each scene, 15 to 30 in all."), t("One short sentence at a time. Many watch without sound."), t("End with the name and what to do next.")].map((s) => h("li", {}, s)))));
    const change = (about, all = false) => {
      Object.assign(scene, about);
      if (all) this.redraw();
      else {
        this.drawEasel();
        this.drawStrip();
        this.drawBar();
      }
    };
    const text = (label, value, use, hint = "") => h("label", { class: "field" }, h("span", {}, label), h("input", { type: "text", maxlength: "80", value: value ?? "", placeholder: hint, oninput: (e) => use(e.target.value) }));
    const sounds = this.media.filter((f) => f.kind === "sound");
    return fill(this.knobs,
      h("section", {}, h("h3", {}, scene.card ? t("Title") : scene.source),
        scene.card && [text(t("Large"), scene.card.title, (v) => { scene.card.title = v; change({}); }), text(t("Small"), scene.card.subtitle, (v) => { scene.card.subtitle = v; change({}); }),
          h("div", { class: "roles" }, [["color", t("Middle"), "#1b2350"], ["second_color", t("Edges"), "#070a1c"], ["text_color", t("Words"), "#ffffff"]].map(([key, words, usual]) => h("label", {}, h("input", { type: "color", value: scene.card[key] ?? usual, onchange: (e) => { scene.card[key] = e.target.value; } }), h("span", {}, words))))],
        slider(t("Length"), { min: 0.5, max: Math.max(8, this.lengthOf(scene)), step: 0.1, value: scene.seconds ?? this.lengthOf(scene), show: (v) => `${number(v, 1)} s`, oninput: (v) => change({ seconds: v }) }),
        h("div", { class: "row" },
          h("button", { class: "button", disabled: this.chosen === 0, "aria-label": t("Earlier"), title: t("Earlier"), onclick: () => this.moveScene(this.chosen, this.chosen - 1) }, icon("back")),
          h("button", { class: "button", disabled: this.chosen === this.film.scenes.length - 1, "aria-label": t("Later"), title: t("Later"), onclick: () => this.moveScene(this.chosen, this.chosen + 1) }, icon("right")),
          h("button", { class: "button", onclick: () => { this.film.scenes.splice(this.chosen, 1); this.choose(null); } }, icon("trash"), t("Take out")))),
      !scene.card && h("section", {}, h("h3", {}, t("Words")), text(t("Caption"), scene.caption, (v) => change({ caption: v }), t("Defeat the boss")),
        this.pick(t("Where"), scene.place ?? "bottom", [["top", t("Top")], ["middle", t("Middle")], ["bottom", t("Bottom")]], (place) => change({ place })),
        this.pick(t("How"), scene.style ?? "bold", [["bold", t("Large with an outline")], ["box", t("On a dark label")], ["plain", t("Small and quiet")]], (style) => change({ style }))),
      h("section", {}, h("h3", {}, t("Movement and sound")),
        this.chosen > 0 && this.pick(t("How it begins"), scene.transition ?? "cut", [["cut", t("Cut")], ["fade", t("Fade over")], ["dip", t("Through black")]], (transition) => change({ transition })),
        !scene.card && this.pick(t("Slow move"), scene.move ?? (scene.kind === "picture" ? "zoom_in" : "none"), ["none", "zoom_in", "zoom_out", "left", "right", "up", "down"].map((v) => [v, plain(v)]), (move) => change({ move })),
        sounds.length > 0 && this.pick(t("Sound at the start"), scene.sound ?? "", [["", t("None")], ...sounds.map((f) => [f.name, f.name])], (v) => change({ sound: v || undefined }))));
  }

  // --- scenes ---

  lengthOf(scene) {
    if (scene.kind !== "video") return scene.card ? 2.5 : 3;
    return this.media.find((f) => f.kind === "video" && f.name === scene.source)?.info.seconds ?? 3;
  }

  add(scene) {
    this.film.scenes.push({ transition: this.film.scenes.length ? "fade" : "cut", ...scene });
    this.choose(this.film.scenes.length - 1);
  }

  choose(i) {
    this.chosen = i;
    this.playing = null;
    this.redraw();
  }

  moveScene(from, to) {
    const { scenes } = this.film;
    scenes.splice(to, 0, ...scenes.splice(from, 1));
    scenes[0].transition = "cut";
    this.choose(to);
  }

  // --- making ---

  get wanted() {
    if (this.kind === "shot") {
      const { shot } = this;
      return { ...shot, ...this.camera.set, rate: shot.quality === "draft" ? 12 : 24, ...(shot.move === "follow" ? {} : { follow: undefined }) };
    }
    const { shape, quality, scenes, music, volume } = this.film;
    return { shape, quality, ...(music ? { music: { name: music, volume } } : {}), scenes: scenes.map(({ caption, place = "bottom", style = "bold", card, ...rest }) => ({ ...rest, ...(card ? { card: { ...card, subtitle: card.subtitle || undefined } } : {}), ...(caption?.trim() ? { caption: { text: caption.trim(), place, style } } : {}) })) };
  }

  async go() {
    if (this.going) return;
    const name = this.name.value.trim() || this.name.placeholder;
    const { wanted, kind } = this;
    this.going = true;
    this.drawBar();
    const made = await this.app.attempt(() => tool(kind === "shot" ? "forge_render_video" : "forge_edit_video", { ...wanted, name, timeout_s: 3600 }));
    this.going = false;
    if (!made) return this.drawBar();
    for (const { part, says } of made.data.findings) toast(`${t(part)}: ${t(says)}`);
    this.play(made.data.file);
  }

  play(file) {
    this.playing = file;
    this.drawEasel();
    this.drawBar();
  }
}
