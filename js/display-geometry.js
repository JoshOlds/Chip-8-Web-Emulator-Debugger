// js/display-geometry.js — 64×32 display layout math. Always 2:1 aspect.
// No DOM access; unit-tested in web-tests/geometry.test.mjs.

export const MIN_SIZE_FRACTION = 0.25;
export const MAX_SIZE_FRACTION = 1;

/**
 * Compute the display rectangle for a given available box.
 *
 * - 'integer': largest whole-number nearest-neighbor scale that fits (min 1).
 * - 'smooth': stretch a 2:1 rectangle to fit the box (fractional scale).
 *
 * `fraction` (0.25–1) scales the fitted rectangle down by the owner-chosen
 * display size; integer scaling floors the base integer scale so pixels stay
 * crisp at any size, and neither mode shrinks below 1× the base display.
 *
 * Returns { width, height, scale } with width === 2 * height always.
 */
export function computeLayout(boxWidth, boxHeight, mode, fraction = 1) {
  const raw = Number.isFinite(fraction) ? fraction : 1;
  const f = Math.min(MAX_SIZE_FRACTION, Math.max(MIN_SIZE_FRACTION, raw));
  if (mode === 'integer') {
    const baseScale = Math.max(1, Math.floor(Math.min(boxWidth / 64, boxHeight / 32)));
    const scale = Math.max(1, Math.floor(baseScale * f));
    return { width: 64 * scale, height: 32 * scale, scale };
  }
  const baseHeight = Math.min(boxHeight, Math.floor(boxWidth / 2));
  const height = Math.max(32, Math.round(baseHeight * f));
  return { width: 2 * height, height, scale: height / 32 };
}
