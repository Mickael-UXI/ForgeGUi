// Tells the server every 15 seconds that somebody uses the app. A window that is hidden or that
// nobody touches says nothing, so that this time does not count.

import { call } from "./api.js";

const EVERY = 15_000;
const TOUCHED = 2 * 60_000; // so long after the last movement somebody is still reading

export class Pulse {
  constructor(app) {
    this.app = app;
    this.last = Date.now();
    this.time = { session: 0, today: 0, total: 0 };
    for (const kind of ["pointermove", "pointerdown", "keydown", "wheel"]) addEventListener(kind, () => this.touch(), { passive: true, capture: true });
    document.addEventListener("visibilitychange", () => this.beat());
    setInterval(() => this.beat(), EVERY);
    this.beat();
  }

  touch() {
    const away = Date.now() - this.last > TOUCHED;
    this.last = Date.now();
    if (away) this.beat();
  }

  async beat() {
    if (document.hidden || Date.now() - this.last > TOUCHED) return;
    try {
      this.time = await call("POST", "/api/journey/beat", {});
      this.app.areas.journey?.tick(this.time);
    } catch { /* the page says it elsewhere when the app is gone */ }
  }
}
