// Small helpers to build the page. Text always becomes a text node, never HTML.

import { t } from "./i18n.js";

export function h(tag, props = {}, ...children) {
  const el = document.createElement(tag);
  for (const [name, value] of Object.entries(props ?? {})) {
    if (value === undefined || value === null || value === false) continue;
    if (name.startsWith("on")) el.addEventListener(name.slice(2), value);
    else if (name === "class") el.className = value;
    else if (name in el && typeof value !== "string") el[name] = value;
    else el.setAttribute(name, value === true ? "" : value);
  }
  el.append(...real(children));
  return el;
}

const real = (children) => children.flat(4).filter((c) => c !== null && c !== undefined && c !== false);

/** Put other children into an element. Nothing at all is no element, so it may be asked for freely. */
export const fill = (el, ...children) => el?.replaceChildren(...real(children));

const SVG = "http://www.w3.org/2000/svg";

export function icon(name) {
  const svg = document.createElementNS(SVG, "svg");
  svg.setAttribute("class", "icon");
  svg.setAttribute("aria-hidden", "true");
  const use = document.createElementNS(SVG, "use");
  use.setAttribute("href", `#i-${name}`);
  svg.append(use);
  return svg;
}

export const byId = (id) => document.getElementById(id);

const READING_MS = 25000; // of a problem with advice, which can be long

/** A link that opens in the system's browser. */
export const outside = (href, text, cls) => h("a", { href, class: cls, target: "_blank", rel: "noreferrer noopener" }, text);

export function toast(text, { hint, bad = false, action } = {}) {
  const box = h("div", { class: bad ? "toast bad-toast" : "toast" },
    h("div", {}, h("p", {}, text), hint && h("p", {}, hint)), action, h("button", { class: "quiet small-square", "aria-label": t("Close"), onclick: () => close() }, icon("close")));
  const all = byId("toasts");
  all.append(box);
  if (all.matches(":popover-open")) all.hidePopover();
  all.showPopover(); // again each time, so that it is above a dialog that opened since
  const close = () => {
    box.remove();
    if (!all.childElementCount && all.matches(":popover-open")) all.hidePopover();
  };
  setTimeout(close, bad && hint ? READING_MS : bad || action ? 9000 : 4000);
  return close;
}

// One open menu at a time. Escape and a click elsewhere close it and give the focus back.
let openMenu = null;

export const menuIn = (el) => Boolean(openMenu && el.contains(openMenu.menu));

export function closeMenu(focus = false) {
  if (!openMenu) return;
  const { menu, button } = openMenu;
  openMenu = null;
  menu.remove();
  button.setAttribute("aria-expanded", "false");
  if (focus) button.focus();
  dispatchEvent(new Event("menuclosed"));
}

/** `find` adds a field that filters: a function that gets the words and returns the items. */
export function toggleMenu(button, items, { right = false, up = false, wide = false, find = null, hint = "" } = {}) {
  const same = openMenu?.button === button;
  closeMenu();
  if (same) return;
  const list = [items].flat().filter(Boolean);
  const menu = h("div", { class: `menu${right ? " right" : ""}${up ? " up" : ""}${wide ? " wide" : ""}` }, list);
  if (find) {
    const field = h("input", { type: "search", placeholder: hint, "aria-label": hint, oninput: () => {
      fill(menu, field, ...[find(field.value.trim().toLowerCase())].flat(2).filter(Boolean));
    } });
    menu.prepend(field);
  }
  button.after(menu);
  const [at, space] = [button.getBoundingClientRect(), menu.getBoundingClientRect().height + 8];
  if (!up && at.bottom + space > innerHeight && at.top > innerHeight - at.bottom) menu.classList.add("up"); // the side with room
  button.setAttribute("aria-expanded", "true");
  openMenu = { menu, button };
  menu.addEventListener("click", (event) => {
    if (event.target.closest("button, a")) closeMenu();
  });
  menu.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && event.target.type === "search") menu.querySelector("button")?.click();
    if (event.key !== "ArrowDown" && event.key !== "ArrowUp") return;
    event.preventDefault();
    const all = [...menu.querySelectorAll("input, button")];
    const step = event.key === "ArrowDown" ? 1 : -1;
    all[(all.indexOf(document.activeElement) + step + all.length) % all.length]?.focus();
  });
  menu.querySelector("input, button")?.focus();
}

document.addEventListener("pointerdown", (event) => {
  if (openMenu && !openMenu.menu.contains(event.target) && !openMenu.button.contains(event.target)) closeMenu();
});
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape") closeMenu(true);
});

/** Ask for one line of text. Resolves with it, or with null. */
export function askText(title, { label, value = "", go, close }) {
  return new Promise((resolve) => {
    let answer = null;
    const input = h("input", { type: "text", value, maxlength: "300", required: true });
    const box = dialog(title, h("div", { class: "dialog-body" }, h("form", { onsubmit: (e) => {
      e.preventDefault();
      answer = input.value.trim() || null;
      box.close();
    } }, h("label", { class: "field" }, h("span", {}, label), input),
    h("div", { class: "row end" }, h("button", { class: "button main" }, go)))), { size: "small", close, onclose: () => resolve(answer) });
    input.select();
  });
}

/** Ask before something that is hard to take back. */
export function confirm(title, text, { go, keep, close }) {
  return new Promise((resolve) => {
    let answer = false;
    const box = dialog(title, h("div", { class: "dialog-body" }, h("p", {}, text), h("div", { class: "row end" },
      h("button", { class: "button", onclick: () => box.close() }, keep),
      h("button", { class: "button main", onclick: () => { answer = true; box.close(); } }, go))), { size: "small", close, onclose: () => resolve(answer) });
  });
}

/** A slider with its value beside it. `oninput` gets the number. */
export function slider(label, { min, max, step = "any", value, show = (v) => v, title, oninput }) {
  const said = h("output", {}, show(value));
  const input = h("input", { type: "range", min: String(min), max: String(max), step: String(step), value: String(value), oninput: () => { draw(); oninput(Number(input.value)); } });
  const draw = () => {
    input.style.setProperty("--part", `${((input.value - min) / (max - min)) * 100}%`);
    said.textContent = show(Number(input.value));
  };
  draw();
  return h("label", { class: "slide", title }, h("span", {}, label), said, input);
}

export function dialog(title, content, { size = "", close = "Close", onclose } = {}) {
  const box = h("dialog", { class: size, "aria-label": title });
  box.append(
    h("div", { class: "dialog-top" }, h("h2", {}, title),
      h("button", { class: "quiet square", "aria-label": close, onclick: () => box.close() }, icon("close"))),
    ...[content].flat());
  box.addEventListener("close", () => { box.remove(); onclose?.(); });
  box.addEventListener("click", (event) => { if (event.target === box) box.close(); });
  document.body.append(box);
  box.showModal();
  return box;
}
