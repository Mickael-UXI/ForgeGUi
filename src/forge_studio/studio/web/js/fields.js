// Forms that are drawn from the schema of a tool, so that every tool can be used by hand.

import { h, slider } from "./dom.js";
import { known, number, plain, t } from "./i18n.js";

const HIDDEN = new Set(["snapshot"]); // the automatic way back stays on
const COLOUR = /(^|_)colou?r$/;
const ONE_OBJECT = new Set(["target", "object", "surface", "cutter", "active", "source"]);
const MANY_OBJECTS = new Set(["objects", "names", "sources", "targets", "cutters"]);

/** `objects`: names to choose from. `start`: values to begin with. `only`: show just these. `leave`: hide these. `titles`: what else than its name stands over a field. */
export function formFor(schema, { objects = [], start = {}, only = null, leave = [], about = false, titles = {} } = {}) {
  const context = { defs: schema.$defs ?? {}, objects, about, titles };
  const fields = Object.entries(schema.properties ?? {})
    .filter(([name]) => !HIDDEN.has(name) && !leave.includes(name) && (!only || only.includes(name)))
    .map(([name, raw]) => [name, field(name, raw, { ...context, value: start[name], required: (schema.required ?? []).includes(name) })]);
  if (only) fields.sort(([a], [b]) => only.indexOf(a) - only.indexOf(b));
  return {
    el: h("div", { class: "fields" }, fields.map(([, f]) => f.el)),
    /** What was filled in; an empty field is left out, so that the tool uses its default. */
    read() {
      const values = {};
      for (const [name, f] of fields) {
        const value = f.read();
        if (value !== undefined) values[name] = value;
      }
      return { ...Object.fromEntries(Object.entries(start).filter(([name]) => !fields.some(([n]) => n === name))), ...values };
    },
  };
}

function solve(raw, defs) {
  let spec = { ...raw };
  let optional = false;
  if (spec.anyOf) {
    optional = spec.anyOf.some((s) => s.type === "null");
    const kinds = spec.anyOf.filter((s) => s.type !== "null");
    spec = { ...(kinds.length === 1 ? kinds[0] : { kinds }), description: spec.description, default: spec.default };
  }
  if (spec.$ref) spec = { ...defs[spec.$ref.split("/").at(-1)], ...spec };
  return { spec, optional };
}

function field(name, raw, context) {
  const { spec, optional } = solve(raw, context.defs);
  const { objects, value, required, about } = context;
  const first = value ?? spec.default ?? undefined;
  const title = context.titles[name] ?? plain(name);
  const words = spec.description && known(spec.description);
  const frame = (control, tag = "label") => h(tag, { class: "field", title: words ?? spec.description },
    h("span", {}, title, required && h("i", { title: t("Needed") }, " *")), control, about && words && h("small", { class: "dim" }, words));

  if (spec.enum) return choice(name, spec, first, optional || (!required && first === undefined), frame);
  if (spec.type === "boolean") {
    const box = h("input", { type: "checkbox", checked: first === true });
    return { el: h("label", { class: "switch", title: words ?? spec.description }, box, h("span", {}, title)), read: () => (box.checked === (spec.default ?? false) ? undefined : box.checked) };
  }
  if (spec.type === "string" && ONE_OBJECT.has(name) && objects.length) return choice(name, { ...spec, enum: objects }, first ?? objects[0], optional, frame, false);
  if (spec.type === "string" && COLOUR.test(name) || spec.type === "string" && context.colours) return colour(spec, first, frame);
  if (spec.type === "string") {
    const long = (spec.maxLength ?? 0) > 200;
    const box = h(long ? "textarea" : "input", { type: long ? undefined : "text", class: long ? "box" : undefined, rows: "3", value: first ?? "", maxlength: spec.maxLength && String(spec.maxLength), required });
    if (long) box.value = first ?? "";
    return { el: frame(box), read: () => box.value.trim() || undefined };
  }
  if (spec.type === "number" || spec.type === "integer") return amount(name, title, spec, first, required, words, frame);
  if (spec.type === "array" && spec.maxItems === 3 && spec.minItems === 3) return vector(first, frame, required);
  if (spec.type === "array") {
    const items = solve(spec.items ?? {}, context.defs).spec;
    if (items.enum) return several(items.enum, first ?? [], frame, (v) => plain(v), spec.minItems ? 1 : 0);
    if (items.type === "string" && MANY_OBJECTS.has(name) && objects.length) return several(objects, first ?? [], frame, (v) => v, 1);
    if (items.type === "string") {
      const box = h("input", { type: "text", placeholder: t("Separate them with commas"), value: (first ?? []).join(", "), required });
      return { el: frame(box), read: () => { const all = box.value.split(",").map((v) => v.trim()).filter(Boolean); return all.length ? all : undefined; } };
    }
  }
  if (spec.type === "object" && spec.properties) {
    const colours = Object.keys(spec.properties).every((n) => solve(spec.properties[n], context.defs).spec.maxLength === 20);
    const inner = Object.entries(spec.properties).map(([n, s]) => [n, field(n, s, { ...context, colours, value: value?.[n], required: (spec.required ?? []).includes(n) })]);
    const read = () => {
      const all = Object.fromEntries(inner.map(([n, f]) => [n, f.read()]).filter(([, v]) => v !== undefined));
      return Object.keys(all).length ? all : undefined;
    };
    return { el: h("details", { class: "inner", open: required || colours }, h("summary", {}, title), h("div", { class: colours ? "fields colours" : "fields" }, inner.map(([, f]) => f.el))), read };
  }
  return raw_(first, frame, required);
}

function choice(name, spec, first, empty, frame, translate = true) {
  const box = h("select", {}, empty && h("option", { value: "", selected: first === undefined || first === null }, t("Automatic")),
    spec.enum.map((v) => h("option", { value: String(v), selected: v === first }, translate && typeof v === "string" ? plain(v) : String(v))));
  const read = () => {
    const value = spec.enum.find((v) => String(v) === box.value);
    return value === spec.default ? undefined : value;
  };
  return { el: frame(box), read };
}

function amount(name, title, spec, first, required, words, frame) {
  const { minimum, maximum, default: usual } = spec;
  const whole = spec.type === "integer";
  if (name === "seed") {
    const box = h("input", { type: "number", min: "0", max: "2147483647", value: String(first ?? 1) });
    return { el: frame(box), read: () => Number(box.value || 1) };
  }
  if (typeof usual === "number" && minimum !== undefined && maximum !== undefined && maximum - minimum <= 100) {
    let value = first;
    return { el: slider(title, { min: minimum, max: maximum, step: whole ? 1 : (maximum - minimum) / 200, value, title: words, show: (v) => number(v, 2), oninput: (v) => { value = whole ? Math.round(v) : Number(v.toFixed(4)); } }), read: () => (value === usual ? undefined : value) };
  }
  const box = h("input", { type: "number", min: minimum !== undefined && String(minimum), max: maximum !== undefined && String(maximum), step: whole ? "1" : "any", value: String(first ?? ""), placeholder: t("Automatic"), required });
  return { el: frame(box), read: () => (box.value === "" || Number(box.value) === usual ? undefined : Number(box.value)) };
}

function vector(first, frame, required) {
  const boxes = ["x", "y", "z"].map((axis, i) => h("input", { type: "number", step: "any", "aria-label": axis, placeholder: axis, value: first ? String(Number(first[i].toFixed?.(4) ?? first[i])) : "", required }));
  return { el: frame(h("div", { class: "vector" }, boxes), "div"), read: () => (boxes.every((b) => b.value === "") ? undefined : boxes.map((b) => Number(b.value || 0))) };
}

function colour(spec, first, frame) {
  const box = h("input", { type: "color", value: /^#[0-9a-f]{6}$/i.test(first ?? "") ? first : "#9d9da8" });
  const on = h("input", { type: "checkbox", checked: Boolean(first), "aria-label": t("Choose the colour") });
  box.addEventListener("input", () => { on.checked = true; });
  return { el: frame(h("div", { class: "row" }, h("span", { class: "switch" }, on), box), "div"), read: () => (on.checked ? box.value : undefined) };
}

function several(all, first, frame, say, least) {
  const chosen = new Set(first);
  const chips = all.map((value) => h("button", { type: "button", class: "chip", "aria-pressed": String(chosen.has(value)), onclick: (e) => {
    if (chosen.has(value)) chosen.delete(value);
    else chosen.add(value);
    e.currentTarget.setAttribute("aria-pressed", String(chosen.has(value)));
  } }, say(value)));
  return { el: frame(h("div", { class: "chips" }, chips), "div"), read: () => (chosen.size >= Math.max(least, 1) ? all.filter((v) => chosen.has(v)) : undefined) };
}

/** For the few inputs that are too deep for a form. */
function raw_(first, frame, required) {
  const box = h("textarea", { class: "box code", rows: "4", placeholder: "[ ]", spellcheck: "false", required, oninput: () => box.setCustomValidity("") });
  box.value = first === undefined || first === null ? "" : JSON.stringify(first, null, 2);
  return { el: frame(box), read: () => {
    if (!box.value.trim()) return undefined;
    try {
      return JSON.parse(box.value);
    } catch {
      box.setCustomValidity(t("This is not valid JSON."));
      box.reportValidity();
      throw new SyntaxError("JSON");
    }
  } };
}
