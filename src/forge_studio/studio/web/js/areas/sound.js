// Sounds and music: pads that play at once, sliders for every part of the sound, and the project's files.

import { Problem, tool } from "../api.js";
import { fill, h, icon, slider, toast } from "../dom.js";
import { number, plain, t } from "../i18n.js";
import { Library, addressOf, seconds } from "../library.js";

const PADS = ["coin", "jump", "laser", "explosion", "hit", "hurt", "powerup", "click", "blip", "whoosh", "sword", "footstep", "door", "magic", "heal", "drop", "alarm", "win", "lose", "engine", "rain", "wind"];
const MOODS = ["adventure", "happy", "calm", "battle", "mystery", "sad"];
const NOTES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"];
const s = (v) => `${number(v, 2)} s`;
const hz = (v) => `${number(v)} Hz`;
const part = (v) => `${Math.round(v * 100)}%`;
// name, words, smallest, largest, step, how it is written, on a scale that grows by factors
const KNOBS = {
  Pitch: [["pitch", "Pitch", 40, 6000, 0, hz, true], ["slide", "Slide", -48, 48, 0.5, (v) => `${number(v, 1)} st`], ["vibrato", "Vibrato", 0, 12, 0.1, (v) => `${number(v, 1)} st`], ["vibrato_speed", "Vibrato speed", 0, 40, 0.5, hz]],
  Length: [["attack", "Rise", 0, 2, 0.005, s], ["hold", "Hold", 0, 3, 0.01, s], ["release", "Fade", 0, 3, 0.01, s], ["punch", "Punch", 0, 1, 0.01, part]],
  Tone: [["noise", "Noise", 0, 1, 0.01, part], ["duty", "Width", 0.05, 0.95, 0.01, part], ["lowpass", "Cut highs", 60, 20000, 0, hz, true], ["highpass", "Cut lows", 20, 8000, 0, hz, true], ["drive", "Drive", 0, 1, 0.01, part], ["crush", "Old computer", 0, 12, 1, (v) => String(v)]],
  Space: [["echo", "Echo", 0, 0.9, 0.01, part], ["echo_time", "Echo time", 0.01, 1, 0.01, s], ["tremolo", "Tremble", 0, 1, 0.01, part], ["tremolo_speed", "Tremble speed", 0, 40, 0.5, hz], ["volume", "Volume", 0, 1, 0.01, part]],
};

export class Area {
  constructor(app, root) {
    this.app = app;
    this.kind = "sound";
    this.sound = { preset: "coin", seed: 1, settings: {} };
    this.music = { mood: "adventure", key: "C", bars: 8, drums: true, seed: 1 };
    this.recipe = null;
    root.className = "maker";
    this.library = new Library(app, ["sound", "music"], { use: (file) => this.play(file), line: (file) => seconds(file.info.seconds ?? 0) });
    root.append(
      h("div", { class: "maker-side" },
        h("div", { class: "switcher", role: "tablist" }, [["sound", t("Sounds")], ["music", t("Music")]].map(([kind, words]) => h("button", { role: "tab", "data-kind": kind, onclick: () => this.turn(kind) }, words))),
        this.pads = h("div", { class: "pads" }), this.library.el),
      h("div", { class: "maker-main" },
        h("div", { class: "scope" }, this.canvas = h("canvas", { "aria-hidden": "true" }), this.clock = h("span", { class: "size" })),
        this.bar = h("div", { class: "maker-bar" }),
        this.knobs = h("div", { class: "knobs" })));
    new ResizeObserver(() => this.drawWave()).observe(this.canvas.parentElement);
    this.turn("sound");
    this.library.load();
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
    const music = this.kind === "music";
    const now = music ? this.music.mood : this.sound.preset;
    this.pads.classList.toggle("wide", music);
    fill(this.pads, ...(music ? MOODS : PADS).map((name) => h("button", { class: "pad", "aria-pressed": String(name === now), onclick: () => {
      if (music) this.music = { ...this.music, mood: name, tempo: undefined };
      else this.sound = { preset: name, seed: 1, settings: {} };
      this.drawPads();
      this.drawBar();
      this.make(true);
    } }, plain(name))));
  }

  drawBar() {
    const about = this[this.kind];
    this.name = h("input", { type: "text", maxlength: "60", placeholder: plain(about.preset ?? about.mood), "aria-label": t("Name of the file"), onkeydown: (e) => e.key === "Enter" && this.keep() });
    fill(this.bar,
      this.player = h("button", { class: "go", title: t("Play"), "aria-label": t("Play"), onclick: () => (this.source ? this.stop() : this.make(true)) }, icon(this.source ? "stop" : "play")),
      h("button", { class: "button", title: t("The same kind of sound, a little different"), onclick: () => { about.seed = 1 + Math.floor(Math.random() * 1e6); this.make(true); } }, icon("dice"), t("Another one")),
      h("div", { class: "push" }), this.name, h("button", { class: "button main", onclick: () => this.keep() }, t("Save to the project")));
  }

  drawKnobs() {
    if (this.kind === "music") return this.drawMusic();
    const { recipe } = this;
    if (!recipe) return fill(this.knobs);
    const change = (field, value) => {
      this.sound.settings[field] = value;
      this.recipe[field] = value;
      clearTimeout(this.wait);
      this.wait = setTimeout(() => this.make(true, true), 180);
    };
    return fill(this.knobs,
      h("section", {}, h("h3", {}, t("Wave")), h("div", { class: "chips" }, [["sine", t("Round")], ["triangle", t("Soft")], ["square", t("Retro")], ["sawtooth", t("Sharp")], ["noise", t("Noise")]].map(([wave, words]) =>
        h("button", { class: "chip", "aria-pressed": String(recipe.wave === wave), onclick: () => { change("wave", wave); this.drawKnobs(); } }, words))),
      h("label", { class: "switch" }, h("input", { type: "checkbox", checked: recipe.loop, onchange: (e) => change("loop", e.target.checked) }), h("span", {}, t("It repeats")))),
      ...Object.entries(KNOBS).map(([title, all]) => h("section", {}, h("h3", {}, t(title)), all.map(([field, words, min, max, step, show, grows]) => {
        const value = Math.min(Math.max(recipe[field] ?? min, min), max);
        if (!grows) return slider(t(words), { min, max, step, value, show, oninput: (v) => change(field, v) });
        const real = (x) => Math.round(min * (max / min) ** x);
        return slider(t(words), { min: 0, max: 1, step: 0.005, value: Math.log(value / min) / Math.log(max / min), show: (x) => show(real(x)), oninput: (x) => change(field, real(x)) });
      }))));
  }

  drawMusic() {
    const { music } = this;
    const change = (part_) => { Object.assign(music, part_); this.make(Boolean(this.source)); };
    const pick = (words, field, all, say = String) => h("label", { class: "field" }, h("span", {}, words), h("select", { onchange: (e) => change({ [field]: all.find((v) => String(v) === e.target.value) }) }, all.map((v) => h("option", { value: String(v), selected: v === music[field] }, say(v)))));
    fill(this.knobs, h("section", {}, h("h3", {}, t("Tune")),
      pick(t("Key"), "key", NOTES), pick(t("Length"), "bars", [4, 8, 16], (n) => t("{n} bars", { n })),
      slider(t("Speed"), { min: 50, max: 220, step: 1, value: music.tempo ?? this.tempo ?? 120, show: (v) => `${v} bpm`, oninput: (v) => { clearTimeout(this.wait); this.wait = setTimeout(() => change({ tempo: v }), 400); } }),
      h("label", { class: "switch" }, h("input", { type: "checkbox", checked: music.drums, onchange: (e) => change({ drums: e.target.checked }) }), h("span", {}, t("Drums")))),
    h("section", {}, h("h3", {}, t("Good to know")), h("p", { class: "dim" }, t("The tune is composed here on your computer, by rules, and repeats without a gap. The same number gives the same tune."))));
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
      if (this.kind === "sound") {
        this.recipe = facts;
        if (!same) this.drawKnobs();
      } else {
        this.tempo = facts.tempo;
        this.drawKnobs();
      }
      this.repeats = this.kind === "music" || facts.loop;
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
    const style = getComputedStyle(document.documentElement);
    const accent = style.getPropertyValue("--accent");
    this.bars.forEach((v, i) => {
      const high = Math.max(2, v * hgt * 0.86);
      ctx.fillStyle = at !== null && i / bars > at ? "#4a4a55" : accent;
      ctx.beginPath();
      ctx.roundRect(i * 5 + 1, (hgt - high) / 2, 3, high, 1.5);
      ctx.fill();
    });
    this.clock.textContent = seconds(at === null ? this.sample.duration : at * this.sample.duration);
  }

  async keep() {
    const name = this.name.value.trim() || undefined;
    const { arguments: args } = this.wanted;
    const made = await this.app.attempt(() => tool(this.kind === "sound" ? "forge_create_sound" : "forge_create_music", { ...args, name }));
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
