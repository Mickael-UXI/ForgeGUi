// Sounds and music: pads that play at once, sliders for every part of the sound, and the project's files.

import { banner } from "../banners.js";
import { Problem, get, tool } from "../api.js";
import { fill, h, icon, slider, toast } from "../dom.js";
import { number, plain, t } from "../i18n.js";
import { Library, addressOf, seconds } from "../library.js";
import { ink } from "../themes.js";

const TOOLS = { sound: "forge_create_sound", ambience: "forge_create_ambience", music: "forge_create_music" };
const WAVES = [["sine", "Round"], ["triangle", "Soft"], ["square", "Retro"], ["sawtooth", "Sharp"], ["fm", "Bell"], ["pluck", "String"], ["metal", "Metal"], ["throat", "Throat"], ["noise", "Noise"], ["pink", "Soft noise"], ["brown", "Deep noise"]];
const NOTES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"];
const s = (v) => `${number(v, 2)} s`;
const hz = (v) => `${number(v)} Hz`;
const part = (v) => `${Math.round(v * 100)}%`;
// name, words, smallest, largest, step, how it is written, on a scale that grows by factors
const KNOBS = {
  Pitch: [["pitch", "Pitch", 40, 6000, 0, hz, true], ["slide", "Slide", -48, 48, 0.5, (v) => `${number(v, 1)} st`], ["vibrato", "Vibrato", 0, 12, 0.1, (v) => `${number(v, 1)} st`], ["vibrato_speed", "Vibrato speed", 0, 40, 0.5, hz]],
  Length: [["attack", "Rise", 0, 2, 0.005, s], ["hold", "Hold", 0, 3, 0.01, s], ["release", "Fade", 0, 3, 0.01, s], ["punch", "Punch", 0, 1, 0.01, part]],
  Tone: [["noise", "Noise", 0, 1, 0.01, part], ["duty", "Width", 0.05, 0.95, 0.01, part], ["sub", "Deep voice", 0, 1, 0.01, part], ["unison", "Voices", 1, 7, 1, String], ["lowpass", "Cut highs", 60, 20000, 0, hz, true], ["highpass", "Cut lows", 20, 8000, 0, hz, true], ["resonance", "Whistle", 0, 1, 0.01, part], ["drive", "Drive", 0, 1, 0.01, part], ["crush", "Old computer", 0, 12, 1, (v) => String(v)]],
  Repeats: [["echo", "Echo", 0, 0.9, 0.01, part], ["echo_time", "Echo time", 0.01, 1, 0.01, s], ["tremolo", "Tremble", 0, 1, 0.01, part], ["tremolo_speed", "Tremble speed", 0, 40, 0.5, hz], ["volume", "Volume", 0, 1, 0.01, part]],
};

export class Area {
  constructor(app, root) {
    this.app = app;
    this.kind = "sound";
    this.sound = { preset: "coin", seed: 1, settings: {} };
    this.ambience = { place: "forest", seconds: 24, elements: {}, seed: 1 };
    this.music = { mood: "adventure", style: undefined, key: "C", form: "loop", bars: 8, drums: true, stems: false, seed: 1 };
    this.recipe = null;
    root.className = "maker";
    this.library = new Library(app, ["sound", "music"], { use: (file) => this.play(file), line: (file) => seconds(file.info.seconds ?? 0) });
    root.append(
      h("div", { class: "maker-side" }, banner("sound", t("Sounds and music")),
        h("div", { class: "switcher", role: "tablist" }, [["sound", t("Sounds")], ["ambience", t("Ambience")], ["music", t("Music")]].map(([kind, words]) => h("button", { role: "tab", "data-kind": kind, onclick: () => this.turn(kind) }, words))),
        this.pads = h("div", { class: "pads" }), this.library.el),
      h("div", { class: "maker-main" },
        h("div", { class: "scope" }, this.canvas = h("canvas", { "aria-hidden": "true" }), this.clock = h("span", { class: "size" })),
        this.bar = h("div", { class: "maker-bar" }),
        this.knobs = h("div", { class: "knobs" })));
    new ResizeObserver(() => this.drawWave()).observe(this.canvas.parentElement);
    this.library.load();
    app.attempt(async () => {
      this.choices = await get("/api/media/choices");
      this.turn("sound");
    });
  }

  show() {
    this.drawWave();
  }

  hide() {
    this.stop();
  }

  take(event) {
    if (event.kind === "media") this.library.load();
    else if (event.kind === "stage" && event.project?.slug !== this.slug) {
      this.slug = event.project?.slug;
      this.library.load();
    }
  }

  save() {
    this.keep();
  }

  // --- drawing ---

  turn(kind) {
    if (!this.choices) return;
    this.kind = kind;
    this.stop();
    for (const button of this.pads.parentElement.querySelectorAll("[data-kind]")) button.setAttribute("aria-selected", String(button.dataset.kind === kind));
    this.drawPads();
    this.drawBar();
    this.sample = null;
    this.clock.textContent = "";
    this.drawWave();
    this.drawKnobs();
    this.make(false);
  }

  drawPads() {
    const { kind } = this;
    const field = { sound: "preset", ambience: "place", music: "mood" }[kind];
    const pad = (name) => h("button", { class: "pad", "aria-pressed": String(name === this[kind][field]), onclick: () => {
      if (kind === "music") this.music = { ...this.music, mood: name, tempo: undefined };
      else if (kind === "ambience") this.ambience = { ...this.ambience, place: name, elements: {} };
      else this.sound = { preset: name, seed: 1, settings: {}, takes: this.sound.takes };
      for (const other of this.pads.querySelectorAll(".pad")) other.setAttribute("aria-pressed", String(other.dataset.name === name));
      this.drawBar();
      this.make(true);
    }, "data-name": name }, plain(name));
    this.pads.classList.toggle("wide", kind !== "sound");
    const groups = { sound: this.choices.sounds, ambience: { "": this.choices.places }, music: { "": this.choices.moods } }[kind];
    fill(this.pads, ...Object.entries(groups).flatMap(([title, names]) => [title && h("h3", {}, plain(title)), ...names.map(pad)]).filter(Boolean));
  }

  drawBar() {
    const about = this[this.kind];
    this.name = h("input", { type: "text", maxlength: "60", placeholder: plain(about.preset ?? about.place ?? about.mood), "aria-label": t("Name of the file"), onkeydown: (e) => e.key === "Enter" && this.keep() });
    fill(this.bar,
      this.player = h("button", { class: "go", title: t("Play"), "aria-label": t("Play"), onclick: () => (this.source ? this.stop() : this.make(true)) }, icon(this.source ? "stop" : "play")),
      h("button", { class: "button", title: t("The same kind of sound, a little different"), onclick: () => { about.seed = 1 + Math.floor(Math.random() * 1e6); this.make(true); } }, icon("dice"), t("Another one")),
      h("div", { class: "push" }), this.name, h("button", { class: "button main", onclick: () => this.keep() }, t("Save to the project")));
  }

  drawKnobs() {
    if (this.kind === "music") return this.drawMusic();
    if (this.kind === "ambience") return this.drawAmbience();
    const { recipe } = this;
    if (!recipe) return fill(this.knobs);
    const change = (field, value) => {
      this.sound.settings[field] = value;
      this.recipe[field] = value;
      clearTimeout(this.wait);
      this.wait = setTimeout(() => this.make(true, true), 180);
    };
    return fill(this.knobs,
      h("section", {}, h("h3", {}, t("Wave")), h("div", { class: "chips" }, WAVES.map(([wave, words]) =>
        h("button", { class: "chip", "aria-pressed": String(recipe.wave === wave), onclick: () => { change("wave", wave); this.drawKnobs(); } }, t(words)))),
      h("label", { class: "switch" }, h("input", { type: "checkbox", checked: recipe.loop, onchange: (e) => change("loop", e.target.checked) }), h("span", {}, t("It repeats")))),
      this.drawRoom(),
      ...Object.entries(KNOBS).map(([title, all]) => h("section", {}, h("h3", {}, t(title)), all.map(([field, words, min, max, step, show, grows]) => {
        const value = Math.min(Math.max(recipe[field] ?? min, min), max);
        if (!grows) return slider(t(words), { min, max, step, value, show, oninput: (v) => change(field, v) });
        const real = (x) => Math.round(min * (max / min) ** x);
        return slider(t(words), { min: 0, max: 1, step: 0.005, value: Math.log(value / min) / Math.log(max / min), show: (x) => show(real(x)), oninput: (x) => change(field, real(x)) });
      }))));
  }

  /** The room around the sound, and how many files are made of it. */
  drawRoom() {
    const { sound } = this;
    const change = (about) => { Object.assign(sound, about); clearTimeout(this.wait); this.wait = setTimeout(() => this.make(true, true), 180); };
    return h("section", {}, h("h3", {}, t("Room")),
      h("label", { class: "field" }, h("span", {}, t("Heard in")), h("select", { onchange: (e) => change({ space: e.target.value }) }, this.choices.spaces.map((v) => h("option", { value: v, selected: v === (sound.space ?? this.facts.space) }, plain(v))))),
      slider(t("How much of the room"), { min: 0, max: 1, step: 0.01, value: sound.space_amount ?? this.facts.space_amount ?? 0, show: part, oninput: (v) => change({ space_amount: v }) }),
      slider(t("Files that differ a little"), { min: 1, max: 8, step: 1, value: sound.takes ?? 1, show: String, oninput: (v) => { sound.takes = v; } }),
      h("label", { class: "switch" }, h("input", { type: "checkbox", checked: Boolean(sound.stereo), onchange: (e) => change({ stereo: e.target.checked }) }), h("span", {}, t("Stereo, for sounds without a place in the world"))));
  }

  drawAmbience() {
    const { ambience } = this;
    const change = (about) => { Object.assign(ambience, about); clearTimeout(this.wait); this.wait = setTimeout(() => this.make(true, true), 400); };
    const now = this.facts?.elements ?? {};
    fill(this.knobs,
      h("section", {}, h("h3", {}, t("What you hear")), this.choices.elements.map((name) => slider(plain(name), { min: 0, max: 1, step: 0.01, value: ambience.elements[name] ?? now[name] ?? 0, show: part, oninput: (v) => change({ elements: { ...ambience.elements, [name]: v } }) }))),
      h("section", {}, h("h3", {}, t("Length")), slider(t("Until it repeats"), { min: 6, max: 60, step: 1, value: ambience.seconds, show: s, oninput: (v) => change({ seconds: v }) }),
        h("p", { class: "dim" }, t("It repeats without a gap. Longer is less noticeable, and a larger file."))));
  }

  drawMusic() {
    const { music, choices } = this;
    const change = (part_) => { Object.assign(music, part_); this.make(Boolean(this.source)); };
    const pick = (words, field, all, say = String) => h("label", { class: "field" }, h("span", {}, words), h("select", { onchange: (e) => change({ [field]: all.find((v) => String(v) === e.target.value) }) }, all.map((v) => h("option", { value: String(v), selected: v === music[field] }, say(v)))));
    fill(this.knobs, h("section", {}, h("h3", {}, t("Tune")),
      h("label", { class: "field" }, h("span", {}, t("Style")), h("select", { onchange: (e) => change({ style: e.target.value || undefined, tempo: undefined }) }, h("option", { value: "" }, t("One that suits the mood")), choices.styles.map((v) => h("option", { value: v, selected: v === music.style }, plain(v))))),
      h("label", { class: "field" }, h("span", {}, t("Form")), h("select", { onchange: (e) => { const form = e.target.value; change({ form, bars: choices.forms[form].includes(music.bars) ? music.bars : 16 }); this.drawMusic(); } }, h("option", { value: "loop", selected: music.form === "loop" }, t("Repeats without a gap")), h("option", { value: "full", selected: music.form === "full" }, t("With a beginning and an end")))),
      pick(t("Length"), "bars", choices.forms[music.form], (n) => t("{n} bars", { n })), pick(t("Key"), "key", NOTES),
      slider(t("Speed"), { min: 50, max: 220, step: 1, value: music.tempo ?? this.tempo ?? 120, show: (v) => `${v} bpm`, oninput: (v) => { clearTimeout(this.wait); this.wait = setTimeout(() => change({ tempo: v }), 400); } }),
      h("label", { class: "switch" }, h("input", { type: "checkbox", checked: music.drums, onchange: (e) => change({ drums: e.target.checked }) }), h("span", {}, t("Drums"))),
      h("label", { class: "switch" }, h("input", { type: "checkbox", checked: music.stems, onchange: (e) => { music.stems = e.target.checked; } }), h("span", {}, t("Also save melody, chords, bass and drums as files of their own")))),
    h("section", {}, h("h3", {}, t("Good to know")), h("p", { class: "dim" }, t("The tune is composed here on your computer, by rules. The same number gives the same tune. For a melody of your own, ask the agents: they can write it note by note."))));
  }

  // --- sound ---

  get context() {
    this.audio ??= new AudioContext();
    if (this.audio.state === "suspended") this.audio.resume();
    return this.audio;
  }

  get wanted() {
    const about = this[this.kind];
    return { kind: this.kind, arguments: Object.fromEntries(Object.entries(about).filter(([, v]) => v !== undefined)) };
  }

  make(play, same = false) {
    const turn = this.turnNumber = (this.turnNumber ?? 0) + 1;
    if (play) this.context; // while it is still the user's click
    const slow = setTimeout(() => fill(this.player, h("span", { class: "spin" })), 250); // a tune takes a moment
    return this.app.attempt(async () => {
      const { data, facts } = await tryOut(this.wanted).finally(() => {
        clearTimeout(slow);
        if (turn === this.turnNumber) fill(this.player, icon(this.source ? "stop" : "play"));
      });
      if (turn !== this.turnNumber) return;
      this.audio ??= new AudioContext();
      this.sample = await this.audio.decodeAudioData(data);
      this.facts = facts;
      this.recipe = facts.recipe ?? null;
      this.tempo = facts.tempo;
      if (!same) this.drawKnobs();
      this.repeats = facts.loop;
      this.drawWave();
      if (play) this.sing(this.sample, this.repeats);
    });
  }

  async play(file) {
    await this.app.attempt(async () => {
      const answer = await fetch(addressOf(file));
      if (!answer.ok) throw new Problem({ message: "This file is gone." });
      this.sample = await this.context.decodeAudioData(await answer.arrayBuffer());
      this.drawWave();
      this.sing(this.sample, false);
    });
  }

  sing(sample, repeats) {
    this.stop();
    const source = this.context.createBufferSource();
    source.buffer = sample;
    source.loop = repeats;
    source.connect(this.context.destination);
    source.start();
    source.onended = () => { if (this.source === source) this.stop(); };
    this.source = source;
    this.began = this.context.currentTime;
    fill(this.player, icon("stop"));
    const tick = () => {
      if (this.source !== source) return;
      this.drawWave(((this.context.currentTime - this.began) % sample.duration) / sample.duration);
      requestAnimationFrame(tick);
    };
    tick();
  }

  stop() {
    const { source } = this;
    this.source = null;
    try { source?.stop(); } catch { /* it had ended */ }
    fill(this.player, icon("play"));
    if (source) this.drawWave();
  }

  drawWave(at = null) {
    const { clientWidth: w, clientHeight: hgt } = this.canvas.parentElement;
    if (!w || !hgt) return;
    const by = Math.min(devicePixelRatio, 2);
    if (this.canvas.width !== Math.round(w * by) || this.canvas.height !== Math.round(hgt * by)) Object.assign(this.canvas, { width: Math.round(w * by), height: Math.round(hgt * by) });
    const ctx = this.canvas.getContext("2d");
    ctx.setTransform(by, 0, 0, by, 0, 0);
    ctx.clearRect(0, 0, w, hgt);
    if (!this.sample) return;
    const data = this.sample.getChannelData(0);
    const bars = Math.floor(w / 5);
    if (this.barsOf !== this.sample || this.bars?.length !== bars) {
      this.barsOf = this.sample;
      this.bars = Array.from({ length: bars }, (_, i) => {
        let most = 0;
        const from = Math.floor((i / bars) * data.length);
        const to = Math.max(from + 1, Math.floor(((i + 1) / bars) * data.length));
        for (let j = from; j < to; j += Math.max(1, Math.floor((to - from) / 60))) most = Math.max(most, Math.abs(data[j]));
        return most;
      });
    }
    this.bars.forEach((v, i) => {
      const high = Math.max(2, v * hgt * 0.86);
      ctx.fillStyle = at !== null && i / bars > at ? ink("edge-up") : ink("accent");
      ctx.beginPath();
      ctx.roundRect(i * 5 + 1, (hgt - high) / 2, 3, high, 1.5);
      ctx.fill();
    });
    this.clock.textContent = seconds(at === null ? this.sample.duration : at * this.sample.duration);
  }

  async keep() {
    const name = this.name.value.trim() || undefined;
    const { arguments: args } = this.wanted;
    const made = await this.app.attempt(() => tool(TOOLS[this.kind], { ...args, name }));
    if (made) {
      this.name.value = "";
      toast(t("Saved as “{name}”", { name: made.data.file.name }));
    }
  }
}

/** Make a sound or an effect without keeping it. */
export async function tryOut(wanted) {
  const answer = await fetch("/api/media/try", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(wanted) });
  if (!answer.ok) throw new Problem((await answer.json()).error);
  return { data: await answer.arrayBuffer(), facts: JSON.parse(answer.headers.get("X-Forge-Facts")) };
}
