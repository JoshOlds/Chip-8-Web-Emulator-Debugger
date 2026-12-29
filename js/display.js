// js/display.js — canvas renderer for the 64×32 CHIP-8 display buffer.
//
// Integer mode: nearest-neighbor upscale with smoothing off (crisp pixels).
// Smooth mode (spec gameplay-window): two-stage resampling — a
// nearest-neighbor upscale to a 4× intermediate buffer (256×128), then a
// smooth transformation to the final rectangle, so source-pixel blocks stay
// legible at high zoom instead of collapsing into a uniform blur.
//
// The offscreen factory is injectable so the draw sequence is unit-testable
// without a DOM (web-tests/display.test.mjs).

export const BACKGROUND_COLOR = '#101010';
export const FOREGROUND_COLOR = '#f0f0f0';

const BASE_WIDTH = 64;
const BASE_HEIGHT = 32;
const SMOOTH_INTERMEDIATE_SCALE = 4; // 256×128 intermediate buffer

// Same palette as the desktop app (QwenChip8 display.py): #101010 / #f0f0f0.
const BACKGROUND_RGB = [0x10, 0x10, 0x10];
const FOREGROUND_RGB = [0xf0, 0xf0, 0xf0];

function defaultCreateOffscreen(width, height) {
  if (typeof OffscreenCanvas === 'function') {
    return new OffscreenCanvas(width, height);
  }
  const canvas = document.createElement('canvas');
  canvas.width = width;
  canvas.height = height;
  return canvas;
}

/**
 * Render one frame.
 *
 * @param ctx        the visible canvas 2D context
 * @param displayBytes 2048-entry Uint8Array (0/1, row-major, y*64+x)
 * @param layout     { width, height, scale } from computeLayout
 * @param mode       'integer' | 'smooth'
 * @param options    { createOffscreen } — injectable for tests
 */
export function renderDisplay(ctx, displayBytes, layout, mode, options = {}) {
  const createOffscreen = options.createOffscreen ?? defaultCreateOffscreen;

  // Background fill (also covers the canvas when the display is blank).
  ctx.fillStyle = BACKGROUND_COLOR;
  ctx.fillRect(0, 0, layout.width, layout.height);

  // Source: a 64×32 image built from the display buffer.
  const source = createOffscreen(BASE_WIDTH, BASE_HEIGHT);
  const sourceCtx = source.getContext('2d');
  const image = ctx.createImageData(BASE_WIDTH, BASE_HEIGHT);
  // Clamp to the 64x32 frame: a short buffer leaves the rest blank (the
  // background fill above) and a long buffer never writes past ImageData.
  const count = Math.min(displayBytes.length, BASE_WIDTH * BASE_HEIGHT);
  for (let i = 0; i < count; i += 1) {
    const rgb = displayBytes[i] === 1 ? FOREGROUND_RGB : BACKGROUND_RGB;
    const o = i * 4;
    image.data[o] = rgb[0];
    image.data[o + 1] = rgb[1];
    image.data[o + 2] = rgb[2];
    image.data[o + 3] = 255;
  }
  sourceCtx.putImageData(image, 0, 0);

  if (mode === 'integer') {
    ctx.imageSmoothingEnabled = false;
    ctx.drawImage(source, 0, 0, layout.width, layout.height);
    return;
  }

  // Smooth, two stages: nearest-neighbor to the intermediate buffer, then
  // smooth to the final rectangle.
  const midWidth = BASE_WIDTH * SMOOTH_INTERMEDIATE_SCALE;
  const midHeight = BASE_HEIGHT * SMOOTH_INTERMEDIATE_SCALE;
  const intermediate = createOffscreen(midWidth, midHeight);
  const midCtx = intermediate.getContext('2d');
  midCtx.imageSmoothingEnabled = false;
  midCtx.drawImage(source, 0, 0, midWidth, midHeight);

  ctx.imageSmoothingEnabled = true;
  ctx.drawImage(intermediate, 0, 0, layout.width, layout.height);
}
