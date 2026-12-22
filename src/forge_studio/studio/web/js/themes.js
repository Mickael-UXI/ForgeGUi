// Themes. Each is a few choices in OKLCH; every colour of the app follows from them, and text is
// moved away from its background until it can be read, whatever colour the user picks.

export const THEMES = {
  white: { hue: 265, tint: 0.004, light: true },
  black: { hue: 285, tint: 0.004, black: true },
  purple: { hue: 303, tint: 0.052, accent: [0.8, 0.13] },
  blue: { hue: 262, tint: 0.05, accent: [0.78, 0.12] },
  cyan: { hue: 205, tint: 0.032, accent: [0.85, 0.11] },
};
const READABLE = 4.6; // WCAG AA asks for 4.5
const AGENTS = { straw: [0.84, 0.105, 87], violet: [0.75, 0.09, 312], blue: [0.75, 0.095, 255], hot: [0.76, 0.125, 35], good: [0.8, 0.1, 150], other: [0.79, 0.014, 270] };

// --- colour ---

const gamma = (x) => (x <= 0.0031308 ? 12.92 * x : 1.055 * x ** (1 / 2.4) - 0.055);
const linear = (x) => (x <= 0.04045 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4);

function toLinear([l, c, h]) {
  const [a, b] = [c * Math.cos((h * Math.PI) / 180), c * Math.sin((h * Math.PI) / 180)];
  const [x, y, z] = [l + 0.3963377774 * a + 0.2158037573 * b, l - 0.1055613458 * a - 0.0638541728 * b, l - 0.0894841775 * a - 1.291485548 * b].map((v) => v ** 3);
  return [4.0767416621 * x - 3.3077115913 * y + 0.2309699292 * z, -1.2684380046 * x + 2.6097574011 * y - 0.3413193965 * z, -0.0041960863 * x - 0.7034186147 * y + 1.707614701 * z];
}

/** OKLCH to three bytes. A colour the screen cannot show loses some of its strength. */
export function bytes([l, c, h]) {
  let rgb = toLinear([l, c, h]);
  for (let less = c; less > 0 && rgb.some((v) => v < -0.0005 || v > 1.0005); ) {
    less = Math.max(less - 0.004, 0);
    rgb = toLinear([l, less, h]);
  }
  return rgb.map((v) => Math.round(255 * gamma(Math.min(Math.max(v, 0), 1))));
}

export const hex = (colour) => `#${bytes(colour).map((v) => v.toString(16).padStart(2, "0")).join("")}`;

export function oklch(text) {
  const [r, g, b] = [1, 3, 5].map((i) => linear(parseInt(text.slice(i, i + 2), 16) / 255));
  const [x, y, z] = [0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b, 0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b, 0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b].map(Math.cbrt);
  const [l, a, k] = [0.2104542553 * x + 0.793617785 * y - 0.0040720468 * z, 1.9779984951 * x - 2.428592205 * y + 0.4505937099 * z, 0.0259040371 * x + 0.7827717662 * y - 0.808675766 * z];
  return [l, Math.hypot(a, k), ((Math.atan2(k, a) * 180) / Math.PI + 360) % 360];
}

const weight = (colour) => bytes(colour).map((v) => linear(v / 255)).reduce((sum, v, i) => sum + v * [0.2126, 0.7152, 0.0722][i], 0);

export function contrast(one, two) {
  const [a, b] = [weight(one), weight(two)].sort((x, y) => y - x);
  return (a + 0.05) / (b + 0.05);
}

/** The same colour, lighter or darker, until it can be read on every one of `grounds`. */
function readable([l, c, h], grounds, light, least = READABLE) {
  const step = light ? -0.01 : 0.01;
  let at = l;
  while (at > 0 && at < 1 && grounds.some((ground) => contrast([at, c, h], ground) < least)) at += step;
  return [Math.min(Math.max(at, 0), 1), c, h];
}

// --- the palette ---

/** Every colour by its name in the style sheet. `color` is only used by the theme "custom". */
export function palette({ theme, color, light: bright }) {
  let base = THEMES[theme];
  if (!base) {
    const [l, c, h] = oklch(/^#[0-9a-f]{6}$/i.test(color ?? "") ? color : "#c09fd2");
    base = { hue: h, tint: Math.min(c * (bright ? 0.12 : 0.38), bright ? 0.02 : 0.055), accent: [l, c], light: bright };
  }
  const { hue, tint, light = false, black = false } = base;
  const grey = (l, strength = 1) => [l, tint * strength, hue];
  const c = light
    ? { void: grey(0.985, 0.6), pane: grey(0.965), "pane-up": grey(0.98), box: grey(1, 0), lift: grey(0.94, 1.4), "lift-up": grey(0.9, 1.8), raise: grey(1, 0), edge: grey(0.88, 1.8), "edge-up": grey(0.76, 2), "edge-hi": grey(0.6, 2), dot: grey(0.86, 2) }
    : black
      ? { void: grey(0, 0), pane: grey(0.145), "pane-up": grey(0.175), box: grey(0.12, 0), lift: grey(0.193), "lift-up": grey(0.24, 2), raise: grey(0.285, 2), edge: grey(0.272, 2), "edge-up": grey(0.39, 3), "edge-hi": grey(0.485, 3), dot: grey(0.24, 2) }
      : { void: grey(0.165), pane: grey(0.195), "pane-up": grey(0.215), box: grey(0.15, 0.9), lift: grey(0.24, 1.05), "lift-up": grey(0.29, 1.1), raise: grey(0.33, 1.15), edge: grey(0.33, 1.15), "edge-up": grey(0.45, 1.2), "edge-hi": grey(0.55, 1.2), dot: grey(0.29, 1.2) };
  const grounds = [c.void, c.pane, c.box, c.lift, c["lift-up"]];
  const on = (colour, least) => readable(colour, grounds, light, least);
  c.chalk = on(grey(light ? 0.21 : 0.957, 0.3), 7);
  c.ash = on(grey(light ? 0.47 : 0.7, 1.2));
  c.faint = on(grey(light ? 0.52 : 0.6, 1.2), 3.6); // hints inside empty fields, never the only words
  for (const [name, [l, strength, h]] of Object.entries(AGENTS)) c[name] = on([light ? 0.55 : l, light ? strength * 1.1 : strength, h]);
  const [al, ac] = base.accent ?? (light ? [0.24, 0.006] : [0.95, 0.005]);
  c.accent = on([light ? Math.min(al, 0.56) : Math.max(al, 0.62), ac, hue]);
  c["accent-up"] = [Math.min(Math.max(c.accent[0] + (light ? -0.08 : 0.05), 0.1), 1), ac * 0.8, hue];
  const inks = [grey(light ? 1 : 0.13, 0.3), grey(light ? 0.13 : 1, 0.3)];
  c.ink = inks.find((ink) => contrast(ink, c.accent) >= READABLE) ?? inks[0];
  return { light, colours: Object.fromEntries(Object.entries(c).map(([name, colour]) => [name, hex(colour)])), glow: bytes(c.accent).join(" ") };
}

let now = null;

/** Put the theme on the page. */
export function wear(look, root = document.documentElement) {
  now = palette(look);
  root.toggleAttribute("data-light", now.light);
  root.style.colorScheme = now.light ? "light" : "dark";
  for (const [name, colour] of Object.entries(now.colours)) root.style.setProperty(`--${name}`, colour);
  root.style.setProperty("--glow", now.glow);
  dispatchEvent(new Event("theme"));
}

/** A colour of the theme for what is drawn on a canvas. */
export const ink = (name) => now?.colours[name] ?? "#f1f1f3";

/** A fixed colour, moved until it can be seen on the theme's background. */
export const seen = (colour) => (now ? hex(readable(oklch(colour), [oklch(now.colours.void), oklch(now.colours.pane)], now.light)) : colour);
