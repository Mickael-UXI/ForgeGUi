// Small helpers to build the page. Text always becomes a text node, never HTML.

import { t } from "./i18n.js";
import { BLOW, leave, move, slide } from "./motion.js";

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

/** `picture`: an element that stands before the words. */
export function toast(text, { hint, bad = false, action, picture } = {}) {
  const box = h("div", { class: bad ? "toast bad-toast" : "toast" }, picture,
    h("div", { class: "says" }, h("p", {}, text), hint && h("p", {}, hint)), action, h("button", { class: "quiet small-square", "aria-label": t("Close"), onclick: () => close() }, icon("close")));
  const all = byId("toasts");
  all.append(box);
  if (all.matches(":popover-open")) all.hidePopover();
  all.showPopover(); // again each time, so that it is above a dialog that opened since
  move(box, { opacity: 0, transform: "translateX(48px)" }, { ms: 340, ease: BLOW });
  let gone = false;
  const close = () => {
    if (gone) return;
    gone = true;
    leave(box, { opacity: 0, transform: "translateX(48px)" }, () => {
      const were = [...all.children].map((el) => [el, el.getBoundingClientRect()]);
      box.remove();
      for (const [el, was] of were) if (el !== box) slide(el, was); // the others move up
      if (!all.childElementCount && all.matches(":popover-open")) all.hidePopover();
    });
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

const [GAP, EDGE] = [6, 8]; // from a menu to its button, and to the edge of the window

/** Over or under the button, where there is room, and never outside of the window. A menu over its
 * button is held at its lower end, so that it grows upwards when its content does. */
function placeMenu({ menu, button, right, up }) {
  const at = button.getBoundingClientRect();
  const [above, below] = [at.top, innerHeight - at.bottom].map((room) => room - GAP - EDGE);
  menu.style.setProperty("--room", `${Math.max(above, below)}px`);
  const [wide, high] = [menu.offsetWidth, menu.offsetHeight]; // without the movement of its opening
  const over = up ? above >= high || above > below : below < high && above > below;
  const left = Math.max(EDGE, Math.min(right ? at.right - wide : at.left, innerWidth - EDGE - wide));
  menu.style.setProperty("--room", `${over ? above : below}px`);
  Object.assign(menu.style, { left: `${left}px`, top: over ? "auto" : `${at.bottom + GAP}px`, bottom: over ? `${innerHeight - at.top + GAP}px` : "auto",
    transformOrigin: `${Math.round(at.left + at.width / 2 - left)}px ${over ? "100%" : "0"}` });
  menu.classList.toggle("up", over);
}

/** `find` adds a field that filters: a function that gets the words and returns the items. */
export function toggleMenu(button, items, { right = false, up = false, wide = false, find = null, hint = "" } = {}) {
  const same = openMenu?.button === button;
  closeMenu();
  if (same || !button.isConnected) return;
  const list = [items].flat().filter(Boolean);
  const menu = h("div", { class: `menu${wide ? " wide" : ""}`, popover: "manual" }, list);
  if (find) {
    const field = h("input", { type: "search", placeholder: hint, "aria-label": hint, oninput: () => {
      fill(menu, field, ...[find(field.value.trim().toLowerCase())].flat(2).filter(Boolean));
    } });
    menu.prepend(field);
  }
  button.after(menu);
  menu.showPopover(); // above everything, also above what would cut it off
  placeMenu({ menu, button, right, up });
  move(menu, { opacity: 0, transform: "scale(.92)" }, { ms: 150 }); // out of its button
  button.setAttribute("aria-expanded", "true");
  openMenu = { menu, button, right, up };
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
addEventListener("resize", () => openMenu && placeMenu(openMenu));
document.addEventListener("scroll", (event) => { // its button went somewhere else
  if (openMenu && !openMenu.menu.contains(event.target)) placeMenu(openMenu);
}, true);

/** Ask for one line of text. Resolves with it, or with null. */
/** `from`: the letter where the marked part begins, which typing replaces. */
export function askText(title, { label, value = "", go, close, from = 0 }) {
  return new Promise((resolve) => {
    let answer = null;
    const input = h("input", { type: "text", value, maxlength: "300", required: true });
    const box = dialog(title, h("div", { class: "dialog-body" }, h("form", { onsubmit: (e) => {
      e.preventDefault();
      answer = input.value.trim() || null;
      box.close();
    } }, h("label", { class: "field" }, h("span", {}, label), input),
    h("div", { class: "row end" }, h("button", { class: "button main" }, go)))), { size: "small", close, onclose: () => resolve(answer) });
    input.focus();
    input.setSelectionRange(from, value.length);
  });
}

/** Browsers drop a click when its button leaves the page between press and release, also when the same
 * button comes back at once. News of the agents draw much of this page anew at any moment, so the
 * button that now stands there under the same name gets the click. */
export function keepClicks() {
  const buttonAt = (target) => target?.closest?.("button, a[href], summary");
  const nameOf = (el) => `${el.localName} ${el.getAttribute("aria-label") ?? el.textContent}`;
  let held = null;
  const watch = new MutationObserver((changes) => {
    if (held && changes.some(({ removedNodes }) => [...removedNodes].some((node) => node.contains(held.button)))) held.left = true;
  });
  document.addEventListener("pointerdown", (event) => {
    const button = event.button === 0 && event.pointerType === "mouse" && buttonAt(event.target); // a finger presses and lets go at once
    held = button ? { button, name: nameOf(button) } : null;
    if (held) watch.observe(document, { childList: true, subtree: true });
  }, true);
  document.addEventListener("click", () => { held = null; }, true); // the browser counted it
  document.addEventListener("pointerup", ({ clientX, clientY }) => setTimeout(() => { // after the browser's own click
    watch.disconnect();
    const was = held;
    held = null;
    const now = was?.left && buttonAt(document.elementFromPoint(clientX, clientY));
    if (now && nameOf(now) === was.name) now.click();
  }), true);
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
  move(box, { opacity: 0, transform: "translateY(22px) scale(.96)" }, { ms: 260 });
  return box;
}
