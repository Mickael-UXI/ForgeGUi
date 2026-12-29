// The embers: small living sparks of the forge, one for each agent. Drawn here, pixel by pixel.
// b body, l light, w hottest, e eye, c cheek, a apron, p pocket, h hand, f foot, . nothing

const HEAD = [
  [".........b......", ".......bb.b.....", ".......bbbb....."],
  ["......b.........", "......b.bb......", ".......bbbb....."],
];
const FACE = [
  "......bbllbb....",
  ".....bbllllbb...",
  "....bbllllllbb..",
  "....blwllllwlb..",
  "....blellllelb..",
  "....blellllelb..",
  "....bcllbbllcb..",
  "....bbllllllbb..",
  ".....bbbbbbbb...",
];
const BODY = [
  "....aaaaaaaaaa..",
  "...haaaaaaaaaah.",
  "....aaappppaaa..",
  "....aaaaaaaaaa..",
];
const FEET = ["....ff......ff..", "....ff....ff....", "......ff....ff.."];
export const WIDE = 16;
export const HIGH = 17;

const HEAT = {
  claude: ["#b9812f", "#f0c66a", "#fff1c9"],
  chatgpt: ["#3f6aa8", "#8db8ee", "#e6f1ff"],
  forge: ["#8a5fa6", "#c9a4de", "#f6ecff"], // the guide of the tour
};

function hue(agent) {
  let n = 0;
  for (const c of agent) n = (n * 31 + c.charCodeAt(0)) % 997;
  return (n * 47) % 360;
}

export function heatOf(agent) {
  if (HEAT[agent]) return HEAT[agent];
  const h = hue(agent);
  return [`hsl(${h} 45% 40%)`, `hsl(${h} 62% 70%)`, `hsl(${h} 80% 93%)`];
}

/** An ember at x, y. `mood`: idle, blink, happy, ask; `step`: 0 stands, 1 and 2 walk; `tool`: hammer up or down, pencil, glass. */
export function ember(ctx, x, y, agent, { mood = "idle", step = 0, flame = 0, tool = null, flip = false } = {}) {
  const [body, light, hot] = heatOf(agent);
  const colours = { b: body, l: light, w: hot, e: "#141014", c: body, a: "#4a3a33", p: "#6b5548", h: light, f: "#2b2326" };
  const rows = [...HEAD[flame % 2], ...FACE, ...BODY, FEET[step]];
  const put = (px, py, colour, w = 1, hgt = 1) => {
    ctx.fillStyle = colour;
    ctx.fillRect(x + (flip ? WIDE - px - w : px), y + py, w, hgt);
  };
  rows.forEach((row, j) => [...row].forEach((c, i) => {
    if (c === ".") return;
    let colour = colours[c];
    if (c === "e" && mood === "blink") colour = j === 8 ? colours.e : light;
    if (c === "e" && mood === "happy") colour = j === 7 ? colours.e : light;
    put(i, j, colour);
  }));
  if (tool === "up") { put(14, 5, "#7a5a3c", 1, 8); put(12, 3, "#c9ced6", 4, 3); }
  if (tool === "down") { put(13, 13, "#7a5a3c", 4, 1); put(17, 11, "#c9ced6", 3, 4); }
  if (tool === "pencil") { put(15, 11, "#e8c878", 1, 3); put(15, 14, "#f1f1f3"); }
  if (tool === "glass") { put(14, 9, "#d6dbe4", 3, 1); put(13, 10, "#d6dbe4", 1, 3); put(17, 10, "#d6dbe4", 1, 3); put(14, 13, "#d6dbe4", 3, 1); put(14, 10, "#86b0e655", 3, 3); put(13, 14, "#7a5a3c", 1, 2); }
}

// Who works stands at the anvil: a figure in 22 x 20, so that its hammer has room.
const SMITH = [22, 20];
const BEAT_MS = 180;
const smiths = new Map(); // canvas -> what it does: () => "hammer", "think" or "ask"
let beat = 0;

function work(canvas, agent, doing) {
  const ctx = canvas.getContext("2d");
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  const n = still() ? 0 : beat;
  const down = doing === "hammer" && n % 4 === 3;
  const y = 3 - (doing === "ask" && n % 6 < 2 ? 1 : 0); // it hops, because it waits for the user
  ember(ctx, 0, y, agent, { flame: n, mood: n % 19 === 4 ? "blink" : "idle", tool: doing === "hammer" ? (down ? "down" : "up") : doing === "think" ? "pencil" : null });
  if (down) for (const [x, at] of [[15, 12], [21, 9], [20, 15]]) { ctx.fillStyle = x > 20 ? "#ffe3a0" : "#f0953f"; ctx.fillRect(x, at - (n % 3), 1, 1); }
}

setInterval(() => {
  if (!smiths.size || document.hidden || still()) return;
  beat++;
  for (const [canvas, { agent, doing }] of smiths) {
    if (canvas.isConnected) work(canvas, agent, doing());
    else smiths.delete(canvas);
  }
}, BEAT_MS);

/** A picture of an agent at work. `doing()` says at what: "hammer", "think" or "ask" (it waits). */
export function smith(agent, doing, scale = 2) {
  const canvas = document.createElement("canvas");
  [canvas.width, canvas.height] = SMITH.map((n) => n * scale);
  canvas.className = "smith";
  canvas.setAttribute("aria-hidden", "true");
  canvas.getContext("2d").scale(scale, scale);
  smiths.set(canvas, { agent, doing });
  work(canvas, agent, doing());
  return canvas;
}

/** A still picture of an agent, for lists. */
export function portrait(agent, scale = 2) {
  const canvas = document.createElement("canvas");
  canvas.width = WIDE * scale;
  canvas.height = HIGH * scale;
  canvas.setAttribute("aria-hidden", "true");
  const ctx = canvas.getContext("2d");
  ctx.scale(scale, scale);
  ember(ctx, 0, 0, agent);
  return canvas;
}

export const still = () => document.documentElement.dataset.motion === "off" || matchMedia("(prefers-reduced-motion: reduce)").matches;
