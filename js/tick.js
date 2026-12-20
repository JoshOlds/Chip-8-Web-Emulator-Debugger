// js/tick.js — the cooperative emulation loop's timer (gameplay-window spec:
// the configured cadence affects rendering, not emulated speed). Real elapsed
// seconds are handed to onTick; the core clamps and scales them by speed.
// Pure logic with injectable clock/timers; unit-tested in web-tests/tick.test.mjs.

// Mirrors the core settings schema (settings.py tick-rate bounds).
export const MIN_TICK_RATE_HZ = 30;
export const MAX_TICK_RATE_HZ = 240;
export const DEFAULT_TICK_RATE_HZ = 60;

export class TickScheduler {
  #onTick;
  #now;
  #hz = DEFAULT_TICK_RATE_HZ;
  #timerId = null;
  #lastMs = null;

  constructor({ onTick, now }) {
    this.#onTick = onTick;
    this.#now = now ?? (() => performance.now());
  }

  get tickRateHz() {
    return this.#hz;
  }

  get running() {
    return this.#timerId !== null;
  }

  start() {
    if (this.#timerId !== null) return;
    this.#lastMs = this.#now();
    this.#timerId = setInterval(() => this.fire(), 1000 / this.#hz);
  }

  stop() {
    if (this.#timerId !== null) {
      clearInterval(this.#timerId);
      this.#timerId = null;
    }
  }

  /** Change the cadence live (settings: tick rate applies immediately). */
  setTickRate(hz) {
    if (!Number.isInteger(hz) || hz < MIN_TICK_RATE_HZ || hz > MAX_TICK_RATE_HZ) {
      throw new RangeError(
        `tick rate must be an integer in ${MIN_TICK_RATE_HZ}..${MAX_TICK_RATE_HZ}, got ${hz}`,
      );
    }
    const wasRunning = this.#timerId !== null;
    if (wasRunning) {
      clearInterval(this.#timerId);
      this.#timerId = null;
    }
    this.#hz = hz;
    if (wasRunning) this.start();
  }

  /**
   * Process one tick: compute real elapsed seconds since the last tick and
   * hand them to onTick. Called by the interval; also exposed for
   * deterministic testing. The first fire establishes the baseline (dt 0).
   */
  fire() {
    const nowMs = this.#now();
    if (this.#lastMs === null) this.#lastMs = nowMs;
    const dt = (nowMs - this.#lastMs) / 1000;
    this.#lastMs = nowMs;
    if (dt > 0) this.#onTick(dt);
  }
}
