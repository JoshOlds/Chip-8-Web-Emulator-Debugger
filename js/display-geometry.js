// js/display-geometry.js — 64×32 display layout math. Always 2:1 aspect.
// No DOM access; unit-tested in web-tests/geometry.test.mjs.

/**
 * Compute the display rectangle for a given available box.
 *
 * - 'integer': largest whole-number nearest-neighbor scale that fits (min 1).
 * - 'smooth': stretch a 2:1 rectangle to fit the box (fractional scale).
 *
 * Returns { width, height, scale } with width === 2 * height always.
 */
export function computeLayout(boxWidth, boxHeight, mode) {
  if (mode === 'integer') {
    const scale = Math.max(1, Math.floor(Math.min(boxWidth / 64, boxHeight / 32)));
    return { width: 64 * scale, height: 32 * scale, scale };
  }
  const height = Math.min(boxHeight, Math.floor(boxWidth / 2));
  return { width: 2 * height, height, scale: height / 32 };
}
