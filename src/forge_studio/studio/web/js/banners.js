// The small moving scenes beside the name of an area, drawn pixel by pixel in the theme's colours.
// Every scene is only a function of the beat, so it can be drawn again at any moment.

import { h } from "./dom.js";
import { still } from "./sprites.js";
import { ink } from "./themes.js";

const [WIDE, HIGH, SCALE] = [60, 26, 2];
const BEAT_MS = 125;
const HEART = ["..xx...xx..", ".xxxx.xxxx.", "xxxxxxxxxxx", "xxxxxxxxxxx", "xxxxxxxxxxx", ".xxxxxxxxx.", "..xxxxxxx..", "...xxxxx...", "....xxx....", ".....x....."]
  .flatMap((row, y) => [...row].flatMap((c, x) => (c === "x" ? [[x, y]] : [])));
const POINTER = ["x....", "xx...", "xxx..", "xxxx.", "xxxxx", "xx...", "x...."];

const between = (value, low, high) => Math.min(Math.max(value, low), high);

const SCENES = {
  sound(put, n) {
    for (let i = 0; i < 9; i++) {
      const tall = Math.round(3 + 10 * Math.abs(Math.sin(n * 0.31 + i * 0.9)) + 6 * Math.abs(Math.sin(n * 0.17 + i * 2.1)));
      put(["straw", "violet", "blue"][Math.floor(i / 3)], 3 + i * 5, 24 - tall, 3, tall);
    }
    const y = 7 + Math.round(1.5 * Math.sin(n * 0.4));
    put("chalk", 53, y - 5, 1, 9); put("chalk", 54, y - 5, 3, 2); put("chalk", 50, y + 3, 4, 3);
  },
  pixels(put, n) {
    const done = Math.min((n % 40) * 3, HEART.length);
    for (let i = 0; i < 6 * 5; i++) if ((i + Math.floor(i / 6)) % 2) put("lift", 18 + (i % 6) * 4, 3 + Math.floor(i / 6) * 4, 4, 4);
    HEART.slice(0, done).forEach(([x, y]) => put(y < 3 ? "straw" : y < 6 ? "hot" : "violet", 19 + x * 2, 3 + y * 2, 2, 2));
    const [x, y] = HEART[Math.min(done, HEART.length - 1)];
    for (let i = 0; i < 6; i++) put(i ? "chalk" : "ash", 21 + x * 2 + i, 3 + y * 2 - i, 2, 1);
  },
  interface(put, n) {
    const at = n % 36;
    const way = at < 12 ? at / 12 : at < 20 ? 1 : 1 - (at - 20) / 16;
    const down = at >= 13 && at < 18;
    put("edge-up", 8, 1, 38, 24); put("pane-up", 9, 2, 36, 22); put("edge-up", 9, 2, 36, 4);
    ["hot", "straw", "good"].forEach((c, i) => put(c, 11 + i * 3, 3, 2, 2));
    [0, 1, 2].forEach((i) => put(i === Math.floor(n / 12) % 3 ? "blue" : "raise", 12 + i * 11, 8, 8, 6));
    put(down ? "good" : "accent", 17, 17 + (down ? 1 : 0), 20, 5);
    const [x, y] = [Math.round(52 - 22 * way), Math.round(16 + 3 * way)];
    POINTER.forEach((row, j) => [...row].forEach((c, i) => c === "x" && put("chalk", x + i, y + j)));
  },
  covers(put, n) {
    const up = between((n % 56) / 28, 0, 1);
    put("edge-up", 9, 0, 42, 26); put("pane-up", 11, 2, 38, 22);
    [[15, 5], [24, 8], [43, 5], [38, 10]].forEach(([x, y], i) => (n + i * 5) % 16 > 3 && put("chalk", x, y));
    const sun = Math.round(20 - 14 * up);
    put("straw", 29, sun, 6, 8); put("straw", 28, sun + 1, 8, 6);
    for (let i = 0; i < 9; i++) put("violet", 11 + i, 24 - Math.min(i + 3, 9), 1, Math.min(i + 3, 9));
    for (let i = 0; i < 9; i++) put("violet", 20 + i, 16 + i, 1, 8 - i);
    for (let i = 0; i < 12; i++) { put("blue", 26 + i, 23 - i, 1, 1 + i); put("blue", 38 + i, 12 + i, 1, 12 - i); }
    put("edge-up", 49, 0, 2, 26);
  },
  video(put, n) {
    const roll = n % 15;
    put("edge-up", 0, 2, WIDE, 22);
    for (let i = -1; i < 11; i++) { put("void", i * 6 + 6 - (n % 6), 4, 3, 2); put("void", i * 6 + 6 - (n % 6), 20, 3, 2); }
    for (let i = 0; i < 6; i++) {
      const x = i * 15 - roll;
      const step = Math.floor(n / 15) + i;
      put("pane-up", x, 8, 13, 10); put("raise", x, 16, 13, 2);
      put(["straw", "violet", "blue"][step % 3], x + 5, 13 - [0, 3, 4, 3][step % 4], 3, 3);
    }
    put("hot", 30, 0, 1, HIGH);
  },
  skills(put, n) {
    const turn = (n % 28) / 14;
    put("edge-up", 13, 9, 34, 16); put("chalk", 14, 8, 15, 15); put("chalk", 31, 8, 15, 15); put("ash", 29, 9, 2, 15);
    for (let i = 0; i < 4; i++) { put("edge-hi", 16, 11 + i * 3, 10 - (i % 2) * 3, 1); put("edge-hi", 33, 11 + i * 3, 10 - ((i + 1) % 2) * 3, 1); }
    if (turn < 1) {
      const wide = Math.round(15 * Math.cos(turn * Math.PI));
      put("straw", wide > 0 ? 30 : 30 + wide, 7, Math.max(Math.abs(wide), 1), 15);
    }
    [["violet", 20, 0], ["blue", 38, 5], ["straw", 30, 9]].forEach(([c, x, late]) => {
      const y = 6 - ((n + late) % 14) / 2;
      if (y > 0) { put(c, x, y - 1, 1, 3); put(c, x - 1, y, 3, 1); }
    });
  },
  market(put, n) {
    for (let i = 0; i < 8; i++) { // the awning moves a little in the wind
      const low = Math.sin(n * 0.35 + i * 0.8) > 0.55 ? 1 : 0;
      put(i % 2 ? "chalk" : "hot", 10 + i * 5, 3, 5, 6 + low);
      put(i % 2 ? "chalk" : "hot", 11 + i * 5, 9 + low, 3, 1);
    }
    put("edge-up", 11, 9, 2, 16); put("edge-up", 47, 9, 2, 16); put("raise", 9, 19, 42, 6); put("edge-hi", 9, 18, 42, 1);
    [["violet", 16], ["blue", 27], ["straw", 38]].forEach(([colour, x], i) => {
      const up = Math.max(0, Math.round(3 * Math.sin(n * 0.22 - i * 1.3)));
      put(colour, x, 13 - up, 5, 5); put("chalk", x + 1, 14 - up, 1, 1);
    });
  },
  staff(put, n) {
    const ROWS = [11, 11, 11, 11, 11, 9, 9, 7, 5, 3, 1];
    ROWS.forEach((wide, y) => put("edge-up", 30 - wide - 1, 2 + y * 2, wide * 2 + 2, 2));
    ROWS.slice(1).forEach((below, y) => put("blue", 30 - below + 1, 2 + (y || 0.5) * 2, below * 2 - 2, y ? 2 : 1));
    const at = (n % 32) * 3 - 26; // a light goes over it
    ROWS.forEach((wide, y) => {
      const x = 30 + at - y;
      if (wide > 2 && x > 30 - wide + 1 && x < 30 + wide - 3) put("chalk", x, 3 + y * 2, 2, 2);
    });
    [[24, 9], [26, 11], [28, 13], [30, 11], [32, 9], [34, 7]].forEach(([x, y]) => put("ink", x, y, 2, 3));
  },
  settings(put, n) {
    const gear = (cx, cy, size, teeth, angle, colour) => {
      for (let y = -size; y <= size; y++) for (let x = -size; x <= size; x++) {
        const far = Math.hypot(x, y);
        const tooth = Math.cos(teeth * (Math.atan2(y, x) + angle)) > 0;
        if (far > size * 0.32 && (far < size * 0.74 || (far <= size && tooth))) put(colour, cx + x, cy + y);
      }
    };
    gear(23, 14, 11, 8, n * 0.06, "ash");
    gear(41, 9, 7, 5, 0.3 - n * 0.096, "straw");
  },
};
const POSE = { market: 6, staff: 12, sound: 9, pixels: 39, interface: 15, covers: 28, video: 4, skills: 20, settings: 3 };

const playing = new Map(); // canvas -> {scene, drawn}
let beat = 0;
let looks = 0; // how often the theme changed

function draw(canvas, scene, n) {
  const ctx = canvas.getContext("2d");
  ctx.setTransform(SCALE, 0, 0, SCALE, 0, 0);
  ctx.clearRect(0, 0, WIDE, HIGH);
  SCENES[scene]((colour, x, y, w = 1, high = 1) => {
    ctx.fillStyle = ink(colour);
    ctx.fillRect(Math.round(x), Math.round(y), w, high);
  }, n);
}

addEventListener("theme", () => { looks++; });
setInterval(() => {
  if (document.hidden) return;
  const quiet = still();
  if (!quiet) beat++;
  for (const [canvas, one] of playing) {
    if (!canvas.isConnected) playing.delete(canvas);
    else if (canvas.offsetParent && !(quiet && one.drawn === looks)) {
      draw(canvas, one.scene, quiet ? POSE[one.scene] : beat);
      one.drawn = quiet ? looks : -1;
    }
  }
}, BEAT_MS);

/** The head of an area: its name, and the scene. */
export function banner(scene, title) {
  const canvas = h("canvas", { width: WIDE * SCALE, height: HIGH * SCALE, "aria-hidden": "true" });
  draw(canvas, scene, still() ? POSE[scene] : beat);
  playing.set(canvas, { scene, drawn: -1 });
  return h("div", { class: "banner" }, h("h1", {}, title), canvas);
}
