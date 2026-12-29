// js/throttle.js — debugger refresh throttling (spec debugger-ui: panels
// refresh ~10 Hz while running, instantly on state changes). No DOM access;
// unit-tested in web-tests/throttle.test.mjs.

/**
 * Decides when debugger panels should refresh. While the machine runs,
 * refreshes are throttled to `intervalMs`; a forced refresh (pause, step,
 * halt, reset, ROM load, edit) happens immediately, once. Non-running callers
 * (isRunning = false) refresh every tick.
 */
export class RefreshGate {
  constructor(intervalMs = 100) {
    this._intervalMs = intervalMs;
    this._last = -Infinity;
    this._forced = false;
  }

  shouldRefresh(now, isRunning) {
    if (!isRunning) {
      this._last = now;
      this._forced = false; // a forced refresh must not leak past a non-running call
      return true;
    }
    if (this._forced) {
      this._forced = false;
      this._last = now;
      return true;
    }
    if (now - this._last >= this._intervalMs) {
      this._last = now;
      return true;
    }
    return false;
  }

  /** Force the next shouldRefresh() to return true, once. */
  force() {
    this._forced = true;
  }
}
