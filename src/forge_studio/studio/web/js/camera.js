// A camera on the scene with its light: knobs, and a small picture of what it sees.

import { Problem } from "./api.js";
import { fill, h, icon, slider } from "./dom.js";
import { plain, t } from "./i18n.js";

export const angle = (v) => `${Math.round(v)}°`;

export class Camera {
  /** `size()` gives the width and height of the small picture; `more()` further arguments for it. */
  constructor(app, { look = "hero", floor = false, size = () => [320, 320], more = () => ({}) } = {}) {
    this.app = app;
    this.size = size;
    this.more = more;
    this.set = { look, turn: 25, rise: 8, zoom: 1, lens: 50, tilt: 0, floor };
    this.picture = h("img", { alt: t("What the camera sees"), hidden: true });
    this.empty = h("p", { class: "dim" });
    this.busy = h("span", { class: "spin", hidden: true });
    this.view = h("div", { class: "camera-view" }, this.picture, this.empty, this.busy);
  }

  get hasScene() {
    return this.app.state.stage.objects.length > 0;
  }

  change(about, wait = 350) {
    Object.assign(this.set, about);
    clearTimeout(this.wait);
    this.wait = setTimeout(() => this.see(), wait);
  }

  knobs(looks) {
    const { set } = this;
    return [
      h("section", {}, h("h3", {}, t("Camera")),
        slider(t("Around it"), { min: -180, max: 180, step: 5, value: set.turn, show: angle, oninput: (turn) => this.change({ turn }) }),
        slider(t("Height"), { min: -30, max: 85, step: 1, value: set.rise, show: angle, title: t("From below it looks big, from above it looks small."), oninput: (rise) => this.change({ rise }) }),
        slider(t("Closer"), { min: 0.5, max: 5, step: 0.05, value: set.zoom, show: (v) => `${v.toFixed(2)}×`, oninput: (zoom) => this.change({ zoom }) }),
        slider(t("Lens"), { min: 18, max: 120, step: 1, value: set.lens, show: (v) => `${v} mm`, title: t("A small number exaggerates depth, a large one is calm."), oninput: (lens) => this.change({ lens }) }),
        slider(t("Lean"), { min: -20, max: 20, step: 1, value: set.tilt, show: angle, oninput: (tilt) => this.change({ tilt }) })),
      h("section", {}, h("h3", {}, t("Light")), this.lights = h("div", { class: "chips" }, looks.map((look) => h("button", { class: "chip", "aria-pressed": String(look === set.look), onclick: (e) => {
        for (const chip of this.lights.children) chip.setAttribute("aria-pressed", String(chip === e.currentTarget));
        this.change({ look }, 0);
      } }, plain(look)))),
      h("label", { class: "tick" }, h("input", { type: "checkbox", checked: set.floor, onchange: (e) => this.change({ floor: e.target.checked }, 0) }), h("span", {}, t("Shadow on the ground")))),
    ];
  }

  /** Draw what it sees now. Only the newest request counts. */
  async see() {
    if (!this.hasScene) {
      this.picture.hidden = true;
      this.empty.textContent = t("The scene is empty. Make something in the 3D studio first.");
      return;
    }
    const turn = this.turn = (this.turn ?? 0) + 1;
    if (this.seeing) return; // it looks again when this one is done
    this.seeing = true;
    this.busy.hidden = false;
    try {
      const [width, height] = this.size();
      const answer = await fetch("/api/media/view", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ width, height, samples: 4, ...this.set, ...this.more() }) });
      if (!answer.ok) throw new Problem((await answer.json()).error);
      const address = URL.createObjectURL(await answer.blob());
      if (this.address) URL.revokeObjectURL(this.address);
      this.address = this.picture.src = address;
      this.picture.hidden = false;
      this.empty.textContent = "";
    } catch (problem) {
      this.empty.textContent = problem instanceof Problem ? t(problem.message) : t("The camera could not see the scene.");
    } finally {
      this.seeing = false;
      this.busy.hidden = true;
    }
    if (turn !== this.turn) await this.see();
  }
}

/** A grid of the project's pictures. `chosen(name)` says which are in use, `use(name)` is called by a click. */
export function drawPictures(el, names, { chosen, use, empty }) {
  fill(el, names.length
    ? h("div", { class: "shelf" }, names.map((name) => h("button", { title: name, "aria-label": name, "aria-pressed": String(chosen(name)), onclick: () => use(name) }, h("img", { src: anyPicture(name), alt: "", loading: "lazy" }), chosen(name) && icon("check"))))
    : h("p", { class: "dim" }, empty));
}

export const anyPicture = (name) => `/api/media/picture/any/${encodeURIComponent(name)}`;
