// Movement. Everything new in this app leaves the same forge: it arrives with a blow, a little too far
// and back, it is hot for a moment, and a good one throws sparks. Only transforms, opacity and colour
// change, so that nothing is laid out again. Who wants no movement gets none: see still().

import { still } from "./sprites.js";

export const BLOW = "cubic-bezier(.3, 1.45, .5, 1)"; // too far, and back
export const GLIDE = "cubic-bezier(.2, .8, .3, 1)";

const asleep = () => still() || document.hidden;

/** Move an element once. `from`: how it looks at the beginning, or all steps as a list. Gives the
 * animation, or null when nothing shall move. `stay`: it keeps its last look, because it goes away. */
export function move(el, from, { ms = 240, ease = GLIDE, wait = 0, stay = false } = {}) {
  if (!el || asleep()) return null;
  return el.animate(Array.isArray(from) ? from : [{ ...from, offset: 0 }], { duration: ms, easing: ease, delay: wait, fill: stay ? "both" : "backwards" });
}

/** From where it was (a rectangle) to where it is now. */
export function slide(el, was, how) {
  if (!el || !was || asleep()) return null;
  const now = el.getBoundingClientRect();
  const [x, y] = [was.left - now.left, was.top - now.top];
  return Math.abs(x) + Math.abs(y) < 1 ? null : move(el, { transform: `translate(${x}px, ${y}px)` }, how);
}

/** It goes, and then `gone` takes it away. */
export function leave(el, to, gone, how) {
  const last = move(el, [{}, to], { ms: 150, ...how, stay: true });
  if (last) last.onfinish = gone;
  else gone();
}

const MOST_DEALT = 18; // what comes after them is out of sight or would keep the user waiting

/** Put things on the bench, one after the other. */
export function deal(things, { each = 28, ms = 300 } = {}) {
  [...things].slice(0, MOST_DEALT).forEach((el, i) => move(el, { opacity: 0, transform: "translateY(14px) scale(.95)" }, { ms, ease: BLOW, wait: i * each }));
}

/** Count up to a number. `draw` gets every value on the way, the right one last. */
export function count(to, draw, ms = 800) {
  if (asleep() || !to) return draw(to);
  const start = performance.now();
  const step = (now) => {
    const part = Math.min((now - start) / ms, 1);
    draw(part === 1 ? to : to * (1 - (1 - part) ** 3));
    if (part < 1) requestAnimationFrame(step);
  };
  return requestAnimationFrame(step);
}

// --- sparks ---

const GRAIN = 3; // pixels of a spark, as big as those of the small figures
const HEAT = { dark: ["#fff4d6", "#ffd27a", "#f0953f", "#b3482a"], light: ["#f7b23c", "#ee8338", "#d2551f", "#8f3a16"] }; // from the blow to the last glow
const FALL = 640; // pixels per second and second
const MOST_FIRES = 5;
let fires = 0;

const heat = (part) => HEAT["light" in document.documentElement.dataset ? "light" : "dark"][Math.min(Math.floor(part * 4), 3)];

/** Sparks fly from an element: from its middle, or `high` up in it (0 is its upper edge). They burn above everything else, for less than a second. */
export function sparks(el, { many = 14, force = 1, high: hit = 0.5 } = {}) {
  if (asleep() || !el?.isConnected || fires >= MOST_FIRES) return;
  const at = el.getBoundingClientRect();
  if (!at.width) return;
  const [wide, high] = [Math.round(300 * force), Math.round(260 * force)];
  const canvas = Object.assign(document.createElement("canvas"), { className: "sparks", width: wide, height: high, popover: "manual" });
  canvas.setAttribute("aria-hidden", "true");
  Object.assign(canvas.style, { left: `${at.left + (at.width - wide) / 2}px`, top: `${at.top + at.height * hit - high * 0.6}px` });
  document.body.append(canvas);
  canvas.showPopover();
  fires++;
  const all = Array.from({ length: many }, () => {
    const way = -Math.PI / 2 + (Math.random() - 0.5) * 2.7;
    const speed = (110 + Math.random() * 260) * Math.sqrt(force);
    return { x: Math.cos(way) * speed, y: Math.sin(way) * speed, life: 0.32 + Math.random() * 0.42 };
  });
  const ctx = canvas.getContext("2d");
  const start = performance.now();
  const step = (now) => {
    const age = (now - start) / 1000;
    ctx.clearRect(0, 0, wide, high);
    let alive = 0;
    for (const { x, y, life } of all) {
      if (age > life) continue;
      alive++;
      const size = age / life > 0.6 ? GRAIN - 1 : GRAIN;
      for (const back of [0, 0.022]) { // the spark and its tail
        const then = Math.max(age - back, 0);
        ctx.fillStyle = heat(Math.min((age + back * 6) / life, 1));
        ctx.fillRect(Math.round(wide / 2 + x * then), Math.round(high * 0.6 + y * then + (FALL * then * then) / 2), size, size);
      }
    }
    if (alive) return void requestAnimationFrame(step);
    canvas.remove();
    fires--;
  };
  requestAnimationFrame(step);
}

// --- embers that rise from the anvil while nobody says anything ---

const [TILE, COLUMNS, ROWS] = [3, 60, 44];
const RISES_MS = 90;

/** A canvas in which a few embers rise. It rests when it cannot be seen. */
export function embers(most = 7) {
  const canvas = Object.assign(document.createElement("canvas"), { className: "embers", width: COLUMNS * TILE, height: ROWS * TILE });
  canvas.setAttribute("aria-hidden", "true");
  const ctx = canvas.getContext("2d");
  let all = [];
  const timer = setInterval(() => {
    if (!canvas.isConnected) return void clearInterval(timer);
    if (asleep() || !canvas.offsetParent) {
      if (all.length) ctx.clearRect(0, 0, canvas.width, canvas.height);
      all = [];
      return;
    }
    if (all.length < most && Math.random() < 0.16) all.push({ x: COLUMNS / 2 + (Math.random() - 0.5) * 26, y: ROWS - 6, age: 0, life: 24 + Math.random() * 20, drift: Math.random() - 0.5 });
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    for (const one of all) {
      one.age += 1;
      one.y -= 0.9;
      one.x += one.drift * 0.5 + Math.sin(one.age / 4 + one.life) * 0.3;
      ctx.fillStyle = heat(one.age / one.life);
      ctx.globalAlpha = Math.min(1, 2 - (2 * one.age) / one.life);
      ctx.fillRect(Math.round(one.x) * TILE, Math.round(one.y) * TILE, TILE, TILE);
    }
    ctx.globalAlpha = 1;
    all = all.filter((one) => one.age < one.life && one.y > 0);
  }, RISES_MS);
  return canvas;
}

/** The hammer falls on the anvil, the sparks fly, and the name beside it is hot and cools down. */
export function strike(anvil, name) {
  if (asleep() || !anvil?.isConnected) return;
  const hit = 260;
  anvil.classList.add("struck");
  move(anvil.querySelector(".hammer"), [
    { opacity: 0, transform: "rotate(80deg)" }, { opacity: 1, transform: "rotate(72deg)", offset: 0.14, easing: "cubic-bezier(.7, 0, 1, .6)" },
    { opacity: 1, transform: "rotate(0deg)", offset: 0.32, easing: "ease-out" }, { opacity: 1, transform: "rotate(26deg)", offset: 0.55 }, { opacity: 0, transform: "rotate(34deg)" },
  ], { ms: 820, ease: "linear" });
  move(anvil, [{ transform: "none" }, { transform: "scale(1.05, .86)", offset: 0.18 }, { transform: "scale(.98, 1.05)", offset: 0.5 }, { transform: "none" }], { ms: 380, wait: hit });
  move(name, { color: "var(--hot)", opacity: 0, transform: "translateY(6px)" }, { ms: 700, wait: hit });
  setTimeout(() => sparks(anvil, { many: 34, force: 1.5, high: 0.08 }), hit);
}

// --- another theme spreads from where the user clicked ---

const pointer = { x: innerWidth / 2, y: innerHeight / 2 };
addEventListener("pointerdown", ({ clientX: x, clientY: y }) => Object.assign(pointer, { x, y }), { passive: true, capture: true });

export function spread(change) {
  if (asleep() || !document.startViewTransition) return void change();
  const { x, y } = pointer;
  const far = Math.hypot(Math.max(x, innerWidth - x), Math.max(y, innerHeight - y));
  document.startViewTransition(change).ready.then(() => document.documentElement.animate(
    [{ clipPath: `circle(0 at ${x}px ${y}px)` }, { clipPath: `circle(${far}px at ${x}px ${y}px)` }],
    { duration: 460, easing: "cubic-bezier(.4, 0, .3, 1)", pseudoElement: "::view-transition-new(root)" },
  )).catch(() => {}); // the window was hidden in the meantime: the theme is changed all the same
}
