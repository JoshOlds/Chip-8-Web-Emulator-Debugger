// js/controls.js — main-control enablement rules and speed slider/number
// binding. Pure logic; unit-tested in web-tests/controls.test.mjs.

// Mirrors the core's speed bounds (machine.py MIN_SPEED/MAX_SPEED); the
// machine re-validates at apply time, so these cannot silently drift into a
// wrong effective speed.
export const MIN_SPEED = 0.1;
export const MAX_SPEED = 100;

/**
 * Which main controls are enabled. Step is debug-only (never in the main
 * bar) and allowed only while paused with a ROM; Run resumes a loaded machine;
 * Pause stops advances; Reset reloads the current ROM.
 */
export function buttonStates({ hasRom, state }) {
  if (!hasRom) {
    return { run: false, pause: false, reset: false, step: false };
  }
  if (state === 'running') {
    return { run: false, pause: true, reset: true, step: false };
  }
  return { run: true, pause: false, reset: true, step: true };
}

/**
 * Couples the speed slider and numeric entry to the machine's one speed
 * multiplier. Invalid input (non-finite, out of bounds) is rejected: the
 * previous valid speed remains in effect and `apply` is not called
 * (gameplay-window spec: "Invalid speed is rejected").
 */
export class SpeedBinding {
  #min;
  #max;
  #apply;
  #speed = MIN_SPEED;

  constructor({ min = MIN_SPEED, max = MAX_SPEED, apply }) {
    this.#min = min;
    this.#max = max;
    this.#apply = apply;
  }

  get speed() {
    return this.#speed;
  }

  /**
   * Apply a speed from slider/number input. Returns { ok, speed }; on
   * rejection the tracked speed is unchanged and `apply` is not called.
   */
  setFromInput(raw) {
    const value = typeof raw === 'number' ? raw : Number(String(raw).trim());
    if (!Number.isFinite(value) || value < this.#min || value > this.#max) {
      return { ok: false, speed: this.#speed };
    }
    this.#apply(value);
    this.#speed = value;
    return { ok: true, speed: value };
  }

  /** Update the tracked speed without applying (e.g. settings restore). */
  sync(value) {
    this.#speed = value;
  }
}
