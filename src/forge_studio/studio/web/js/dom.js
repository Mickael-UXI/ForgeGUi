// Small helpers to build the page. Text always becomes a text node, never HTML.

export function h(tag, props = {}, ...children) {
  const el = document.createElement(tag);
  for (const [name, value] of Object.entries(props ?? {})) {
    if (value === undefined || value === null || value === false) continue;
    if (name.startsWith("on")) el.addEventListener(name.slice(2), value);
    else if (name === "class") el.className = value;
    else if (name in el && typeof value !== "string") el[name] = value;
    else el.setAttribute(name, value === true ? "" : value);
  }
  el.append(...children.flat(3).filter((c) => c !== null && c !== undefined && c !== false));
  return el;
}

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

export function toast(text, { hint, bad = false, action } = {}) {
  const box = h("div", { class: bad ? "toast bad-toast" : "toast" },
    h("div", {}, h("p", {}, text), hint && h("p", {}, hint)), action);
  const all = byId("toasts");
  all.append(box);
  if (all.matches(":popover-open")) all.hidePopover();
  all.showPopover(); // again each time, so that it is above a dialog that opened since
  const close = () => {
    box.remove();
    if (!all.childElementCount && all.matches(":popover-open")) all.hidePopover();
  };
  setTimeout(close, bad ? 9000 : action ? 8000 : 4000);
  return close;
}

// One open menu at a time. Escape and a click elsewhere close it and give the focus back.
let openMenu = null;

export function closeMenu(focus = false) {
  if (!openMenu) return;
  const { menu, button } = openMenu;
  openMenu = null;
  menu.remove();
  button.setAttribute("aria-expanded", "false");
  if (focus) button.focus();
}

export function toggleMenu(button, items, { right = false } = {}) {
  const same = openMenu?.button === button;
  closeMenu();
  if (same) return;
  const menu = h("div", { class: right ? "menu right" : "menu" }, items);
  button.after(menu);
  button.setAttribute("aria-expanded", "true");
  openMenu = { menu, button };
  menu.addEventListener("click", (event) => {
    if (event.target.closest("button")) closeMenu();
  });
  menu.addEventListener("keydown", (event) => {
    if (event.key !== "ArrowDown" && event.key !== "ArrowUp") return;
    event.preventDefault();
    const all = [...menu.querySelectorAll("button")];
    const step = event.key === "ArrowDown" ? 1 : -1;
    all[(all.indexOf(document.activeElement) + step + all.length) % all.length]?.focus();
  });
  menu.querySelector("button")?.focus();
}

document.addEventListener("pointerdown", (event) => {
  if (openMenu && !openMenu.menu.contains(event.target) && !openMenu.button.contains(event.target)) closeMenu();
});
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape") closeMenu(true);
});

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
