// Clips and keyframes: the "Animate" panel, the joints on the stage and the timeline under it.

import { tool } from "../api.js";
import { askText, confirm, fill, h, icon, toast } from "../dom.js";
import { number, plain, t } from "../i18n.js";

const CHARACTER = ["idle", "walk", "run", "jump", "attack", "wave", "dance", "sit", "fall"];
const FOUR_LEGS = ["idle", "walk", "run", "jump", "attack", "fall"];
const OBJECT = ["spin", "hover", "swing", "pulse", "bounce", "shake", "open"];
const NEAR = 0.02; // seconds: the same moment

export class Keys {
  constructor(studio) {
    this.studio = studio;
    this.clip = null; // the name of the clip that is shown
    this.edit = null; // {target, name, keys, way, loop, length}
    this.time = 0;
    this.playing = false;
    this.bone = null;
  }

  get view() {
    return this.studio.view;
  }

  get rig() {
    const target = this.edit?.target ?? this.view?.selected;
    return this.studio.scene.rigs.find((r) => r.name === target || r.meshes.includes(target)) ?? null;
  }

  // --- the panel ---

  drawSide() {
    const { scene } = this.studio;
    if (this.edit) return this.drawEditing();
    const chosen = this.view?.selected;
    const { rig } = this;
    const parts = [];
    if (!scene.objects.length) return h("p", { class: "dim pad" }, t("Create a character or an object first. Then it can move here."));
    if (!chosen) parts.push(h("p", { class: "dim pad" }, t("Click a character or an object to make it move.")));
    else {
      const all = rig ? (rig.kind === "quadruped" ? FOUR_LEGS : CHARACTER) : OBJECT;
      parts.push(h("section", {}, h("h3", {}, t("Make “{name}” move", { name: chosen })), h("div", { class: "chips" }, all.map((clip) => h("button", { class: "chip", onclick: () => this.add(clip, chosen, rig) }, plain(clip === "wave" ? "wave hello" : clip)))),
        h("div", { class: "row" }, h("button", { class: "button", onclick: () => this.begin(rig?.name ?? chosen) }, icon("key"), t("Own animation")),
          !rig && h("button", { class: "button", title: t("For a figure that stands on its feet"), onclick: () => this.skeleton(chosen) }, t("Give it a skeleton")))));
    }
    if (scene.clips.length) {
      parts.push(h("section", {}, h("h3", {}, t("Clips")), h("div", { class: "clips" }, scene.clips.map((c) => h("div", { class: c.name === this.clip ? "line now" : "line" },
        h("button", { onclick: () => this.open(c.name, true) }, icon(c.name === this.clip && this.playing ? "pause" : "play"), h("span", {}, c.name), h("span", { class: "size" }, `${number(c.seconds, 1)} s`)),
        h("button", { class: "quiet small-square", title: t("Change its keyframes"), "aria-label": t("Change the keyframes of “{name}”", { name: c.name }), onclick: () => this.change(c) }, icon("pen")),
        h("button", { class: "quiet small-square", title: t("Delete"), "aria-label": t("Delete “{name}”", { name: c.name }), onclick: () => this.remove(c) }, icon("trash")))))));
      parts.push(h("p", { class: "dim pad" }, t("Every clip goes along when you export.")));
    }
    return parts;
  }

  drawEditing() {
    const { edit, rig } = this;
    const pose = this.now();
    const row = (field, title, unit) => {
      const value = pose?.[field] ?? (field === "scale" ? [1, 1, 1] : [0, 0, 0]);
      return h("div", { class: "field" }, h("span", {}, title), h("div", { class: "vector" }, ["x", "y", "z"].map((axis, i) => h("input", { type: "number", step: unit, "aria-label": `${title} ${axis}`, value: String(Number(value[i].toFixed(3))),
        onchange: (e) => { const next = [...value]; next[i] = Number(e.target.value) || 0; this.put({ [field]: next }); } }))));
    };
    return [
      h("section", {}, h("h3", {}, t("Keyframes of “{name}”", { name: edit.name })),
        rig ? h("p", { class: "dim" }, t("Click a joint, turn it with the rings, then go to another moment and turn it again.")) : h("p", { class: "dim" }, t("Move, turn or scale it, then go to another moment and do it again.")),
        rig && h("label", { class: "field" }, h("span", {}, t("Bone")), h("select", { onchange: (e) => this.choose(e.target.value) }, h("option", { value: "" }, t("Choose a joint")), rig.bones.map((b) => h("option", { value: b, selected: b === this.bone }, b)))),
        (!rig || this.bone) && [row("rotation_deg", t("Turn (degrees)"), "5"), row("location", t("Move (metres)"), "0.05"), !rig && row("scale", t("Scale"), "0.1")]),
      h("section", {}, h("div", { class: "row" },
        h("button", { class: "button", title: "I", onclick: () => this.addKey() }, icon("key"), t("Key here")),
        h("button", { class: "button", title: t("So that it repeats without a jump"), onclick: () => this.close() }, t("Repeat the first pose at the end")))),
      h("section", { class: "fields" },
        h("label", { class: "field" }, h("span", {}, t("Length in seconds")), h("input", { type: "number", min: "0.1", max: "600", step: "0.1", value: String(edit.length), onchange: (e) => { edit.length = Math.max(Number(e.target.value) || 1, 0.1); this.draw(); } })),
        h("label", { class: "field" }, h("span", {}, t("Between two keys")), h("select", { onchange: (e) => { edit.way = e.target.value; this.renew(); } }, [["smooth", t("Smooth")], ["linear", t("Even")], ["steps", t("Jumps")]].map(([v, words]) => h("option", { value: v, selected: v === edit.way }, words)))),
        h("label", { class: "switch" }, h("input", { type: "checkbox", checked: edit.loop, onchange: (e) => { edit.loop = e.target.checked; } }), h("span", {}, t("It repeats")))),
      h("div", { class: "row end pad" }, h("button", { class: "button", onclick: () => this.leave() }, t("Cancel")), h("button", { class: "button main", onclick: () => this.save() }, t("Save the clip"))),
    ];
  }

  // --- ready-made clips ---

  add(clip, target, rig) {
    const done = (made) => { this.next = made.data.clips.at(-1)?.name; };
    if (rig) this.studio.run("forge_animate_character", { target, clips: [clip] }, done);
    else this.studio.run("forge_animate_object", { target, clip }, done);
  }

  skeleton(object) {
    this.studio.run("forge_add_rig", { object, kind: "humanoid" }, () => toast(t("It has a skeleton now")));
  }

  open(name, play = false) {
    if (name === this.clip && play) return this.toggle();
    this.length = this.view.load(name);
    this.clip = name;
    this.time = 0;
    this.draw();
    if (play) this.toggle(true);
    return undefined;
  }

  async remove(clip) {
    if (await confirm(t("Delete “{name}”?", { name: clip.name }), t("Undo can bring it back."), { go: t("Delete"), keep: t("Keep it"), close: t("Close") })) this.studio.run("forge_manage_animation", { clip: clip.name, action: "delete" });
  }

  // --- playing ---

  toggle(on = !this.playing) {
    if (!this.clip && !this.edit?.keys.length) return;
    this.playing = on;
    this.view.play(on);
    this.draw();
  }

  passed(time) {
    this.time = time;
    this.moveHead();
  }

  seek(time) {
    this.time = Math.min(Math.max(time, 0), this.edit ? this.edit.length : this.length || 0);
    this.playing = false;
    this.view.play(false);
    this.view.seek(this.time);
    this.draw();
    if (this.edit) this.studio.drawSide();
  }

  // --- own keyframes ---

  async begin(target) {
    const name = await askText(t("Own animation"), { label: t("Name of the clip"), value: t("Move"), go: t("Start"), close: t("Close") });
    if (!name) return;
    this.start({ target, name: name.slice(0, 40), keys: [], way: "smooth", loop: false, length: 1 });
  }

  async change(clip) {
    const found = await this.studio.app.attempt(() => tool("forge_list_animations", { keyframes_of: clip.name }));
    const keys = found?.data.keys;
    if (!keys) return;
    const owner = clip.target.replace(/_Rig$/, "");
    const name = clip.name.startsWith(`${owner}_`) ? clip.name.slice(owner.length + 1) : clip.name;
    this.start({ target: keys.target, name: name.slice(0, 40), way: keys.interpolation, loop: keys.loop, length: Math.max(clip.seconds, 0.1),
      keys: keys.keyframes.map((k) => Object.fromEntries(Object.entries(k).filter(([, v]) => v !== null))) });
  }

  start(edit) {
    this.edit = edit;
    this.clip = null;
    this.bone = null;
    this.time = 0;
    this.playing = false;
    const mesh = this.rig?.meshes[0];
    if (this.view.selected !== edit.target && !mesh) this.view.select(edit.target);
    this.studio.open("animate");
    this.renew();
    this.studio.hold(this.rig ? null : "translate");
  }

  leave() {
    this.edit = null;
    this.bone = null;
    this.view.halt();
    this.studio.hold(null);
    this.draw();
    this.studio.drawSide();
    this.drawJoints();
  }

  choose(bone) {
    this.bone = bone || null;
    this.studio.hold("rotate");
    this.studio.drawSide();
    this.draw();
  }

  /** The bone that is worked on, or nothing for a whole object. */
  get track() {
    return this.rig ? this.bone : null;
  }

  own(track = this.track) {
    return this.edit.keys.filter((k) => (k.bone ?? null) === track).sort((a, b) => a.time - b.time);
  }

  /** The pose at this moment: on a key, or between two. */
  now() {
    const own = this.own();
    if (!own.length) return this.track || this.rig ? null : this.view.placeOf(this.edit.target);
    const before = own.filter((k) => k.time <= this.time + NEAR).at(-1) ?? own[0];
    const after = own.find((k) => k.time >= this.time - NEAR) ?? own.at(-1);
    const part = after.time > before.time ? (this.time - before.time) / (after.time - before.time) : 0;
    const mix = (a, b) => (a && b ? a.map((v, i) => v + (b[i] - v) * part) : a ?? b);
    return Object.fromEntries(["rotation_deg", "location", "scale"].map((f) => [f, mix(before[f], after[f])]).filter(([, v]) => v));
  }

  /** Write a pose at this moment. */
  put(pose) {
    const { edit, track } = this;
    if (this.rig && !track) return void toast(t("Choose a joint first."));
    const own = this.own();
    const time = Number(this.time.toFixed(3));
    let key = own.find((k) => Math.abs(k.time - time) < NEAR);
    if (!own.length && time > NEAR) edit.keys.push({ time: 0, ...(track ? { bone: track } : {}), ...(track ? { rotation_deg: [0, 0, 0] } : this.view.placeOf(edit.target)) });
    if (!key) {
      key = { ...(this.own().length ? this.now() : {}), time, ...(track ? { bone: track } : {}) };
      edit.keys.push(key);
    }
    Object.assign(key, Object.fromEntries(Object.entries(pose).map(([f, v]) => [f, v.map((n) => Number(n.toFixed(4)))])));
    this.renew();
    this.studio.drawSide();
    return undefined;
  }

  posed(bone, pose) {
    const moved = pose.location.some((v) => Math.abs(v) > 1e-4);
    this.put({ rotation_deg: near(pose.rotation_deg, this.now()?.rotation_deg), ...(moved ? { location: pose.location } : {}) });
  }

  placed(place) {
    this.put({ ...place, rotation_deg: near(place.rotation_deg, this.now()?.rotation_deg) });
  }

  addKey() {
    if (!this.edit) return;
    this.put(this.now() ?? (this.track ? { rotation_deg: [0, 0, 0] } : this.view.placeOf(this.edit.target)));
  }

  dropKey() {
    const { edit, track } = this;
    const before = edit.keys.length;
    edit.keys = edit.keys.filter((k) => (k.bone ?? null) !== track || Math.abs(k.time - this.time) >= NEAR);
    if (edit.keys.length === before) return void toast(t("There is no key at this moment."));
    this.renew();
    this.studio.drawSide();
    return undefined;
  }

  close() {
    const { edit } = this;
    for (const track of new Set(edit.keys.map((k) => k.bone ?? null))) {
      const [first] = this.own(track);
      edit.keys = edit.keys.filter((k) => (k.bone ?? null) !== track || Math.abs(k.time - edit.length) >= NEAR);
      edit.keys.push({ ...first, time: edit.length });
    }
    edit.loop = true;
    this.renew();
    this.studio.drawSide();
  }

  save() {
    const { edit } = this;
    if (new Set(edit.keys.map((k) => k.time)).size < 2) return toast(t("An animation needs keys at two moments."), { bad: true });
    return this.studio.run("forge_set_keyframes", { target: edit.target, name: edit.name, keyframes: edit.keys, interpolation: edit.way, loop: edit.loop }, (made) => {
      this.next = made.data.clips.at(-1)?.name;
      this.leave();
      toast(t("The clip is saved"));
      if (this.studio.scene.clips.some((c) => c.name === this.next)) this.renewed();
    });
  }

  /** The keys changed: show them. */
  renew() {
    const { edit } = this;
    edit.length = Math.max(edit.length, ...edit.keys.map((k) => k.time));
    if (edit.keys.length) {
      this.view.preview(edit.target, edit.keys, edit.way);
      this.view.seek(this.time);
    } else this.view.halt();
    this.draw();
  }

  /** The scene was loaded again. */
  renewed() {
    const { clips } = this.studio.scene;
    if (this.edit) {
      if (this.studio.scene.objects.some((o) => o.name === this.edit.target) || this.rig) this.renew();
      else this.leave();
      return;
    }
    const name = clips.some((c) => c.name === this.next) ? this.next : clips.some((c) => c.name === this.clip) ? this.clip : null;
    const goes = this.playing || name === this.next;
    if (name === this.next) this.next = null;
    this.clip = null;
    this.playing = false;
    if (name) {
      this.open(name);
      if (goes) this.toggle(true);
    } else this.draw();
  }

  // --- on the stage ---

  drawJoints() {
    const { joints } = this.studio;
    const { edit, rig } = this;
    joints.hidden = !edit || !rig;
    if (joints.hidden) return fill(joints);
    const found = this.view.joints(rig.name);
    if (joints.childElementCount !== found.length) fill(joints, ...found.map(({ name }) => h("button", { title: name, "aria-label": name, onclick: () => this.choose(name) })));
    found.forEach(({ name, x, y }, i) => {
      const dot = joints.children[i];
      dot.style.transform = `translate(${x}px, ${y}px)`;
      dot.classList.toggle("now", name === this.bone);
      dot.classList.toggle("keyed", edit.keys.some((k) => k.bone === name));
    });
    return undefined;
  }

  // --- the timeline ---

  draw() {
    const box = this.studio.under;
    const { edit } = this;
    box.hidden = !edit && !this.clip;
    if (box.hidden) return;
    const length = edit ? edit.length : this.length || 1;
    this.span = length;
    const every = [0.1, 0.25, 0.5, 1, 2, 5, 10, 30, 60, 120].find((s) => length / s <= 12) ?? 300;
    const marks = [];
    for (let at = 0; at <= length + 1e-6; at += every) marks.push(h("span", { "data-at": String(at / length) }, number(at, 2)));
    const keyed = new Set([...(this.track || !this.rig ? [this.track] : []), ...(edit?.keys.map((k) => k.bone ?? null) ?? [])]);
    const tracks = !edit ? [] : this.rig ? this.rig.bones.filter((b) => keyed.has(b)) : [...keyed];
    fill(box,
      h("div", { class: "transport" },
        h("button", { class: "quiet square", title: t("Play or pause (space)"), "aria-label": this.playing ? t("Pause") : t("Play"), onclick: () => this.toggle() }, icon(this.playing ? "pause" : "play")),
        h("b", {}, edit ? edit.name : this.clip), this.clock = h("span", { class: "size" }),
        h("div", { class: "push" }), edit ? h("span", { class: "size" }, t("{n} keys", { n: edit.keys.length })) : h("button", { class: "quiet square", title: t("Close"), "aria-label": t("Close the clip"), onclick: () => { this.toggle(false); this.view.halt(); this.clip = null; this.draw(); this.studio.drawSide(); } }, icon("close"))),
      h("div", { class: "lanes" },
        h("div", { class: "ruler" }, marks),
        tracks.map((track) => h("div", { class: track === this.track ? "lane now" : "lane" }, h("button", { class: "lane-name", onclick: () => track && this.choose(track) }, track ?? edit.target),
          h("div", { class: "lane-keys" }, this.own(track).map((k) => this.diamond(k, track, length))))),
        this.head = h("div", { class: "head" })));
    for (const el of box.querySelectorAll("[data-at]")) el.style.left = `${el.dataset.at * 100}%`;
    this.scrubber(box.querySelector(".ruler"));
    this.moveHead();
  }

  diamond(key, track, length) {
    const el = h("button", { class: "diamond", "data-at": String(key.time / length), title: `${number(key.time, 2)} s`, "aria-label": t("Key at {n} seconds", { n: number(key.time, 2) }) });
    el.addEventListener("pointerdown", (event) => {
      event.preventDefault();
      if (track !== this.track) { this.bone = track; this.studio.hold("rotate"); }
      const { left, width } = el.parentElement.getBoundingClientRect();
      const from = event.clientX;
      let moved = false;
      const move = (e) => {
        if (!moved && Math.abs(e.clientX - from) < 4) return;
        moved = true;
        key.time = Number((Math.min(Math.max((e.clientX - left) / width, 0), 1) * length).toFixed(2));
        el.style.left = `${(key.time / length) * 100}%`;
      };
      const up = () => {
        removeEventListener("pointermove", move);
        if (moved) this.renew();
        this.seek(key.time);
      };
      addEventListener("pointermove", move);
      addEventListener("pointerup", up, { once: true });
    });
    el.addEventListener("keydown", (e) => { if (e.key === "Enter") this.seek(key.time); if (e.key === "Delete") { this.time = key.time; this.bone = track; this.dropKey(); } });
    return el;
  }

  scrubber(ruler) {
    const to = (event) => {
      const { left, width } = ruler.getBoundingClientRect();
      this.time = Math.min(Math.max((event.clientX - left) / width, 0), 1) * this.span;
      this.view.play(false);
      this.playing = false;
      this.view.seek(this.time);
      this.moveHead();
    };
    ruler.addEventListener("pointerdown", (event) => {
      event.preventDefault();
      to(event);
      addEventListener("pointermove", to);
      addEventListener("pointerup", () => { removeEventListener("pointermove", to); this.seek(this.time); }, { once: true });
    });
  }

  moveHead() {
    if (!this.head) return;
    this.head.style.setProperty("--at", String(this.time / (this.span || 1)));
    this.clock.textContent = `${number(this.time, 2)} s`;
  }
}

/** The same turn, written with the angles closest to the last ones, so that it does not spin round. */
function near(angles, last) {
  return last ? angles.map((a, i) => a + 360 * Math.round((last[i] - a) / 360)) : angles;
}
