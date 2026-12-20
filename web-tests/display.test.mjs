import { test } from 'node:test';
import assert from 'node:assert/strict';
import { renderDisplay, BACKGROUND_COLOR } from '../js/display.js';

const LAYOUT = { width: 768, height: 384, scale: 12 };

function makeRecorder() {
  const rec = {
    calls: [],
    imageSmoothingEnabled: true,
    fillStyle: '',
    fillRect(...args) {
      rec.calls.push({ op: 'fillRect', args, fillStyle: rec.fillStyle });
    },
    drawImage(...args) {
      rec.calls.push({ op: 'drawImage', args, smoothing: rec.imageSmoothingEnabled });
    },
    putImageData(image, ...args) {
      rec.calls.push({ op: 'putImageData', image, args });
    },
    createImageData(width, height) {
      return { width, height, data: new Uint8ClampedArray(width * height * 4) };
    },
    save() {},
    restore() {},
    clearRect() {},
  };
  return rec;
}

function makeHarness() {
  const ctx = makeRecorder();
  const offscreens = [];
  const createOffscreen = (width, height) => {
    const rec = makeRecorder();
    offscreens.push({ width, height, rec });
    return { width, height, getContext: () => rec };
  };
  return { ctx, offscreens, options: { createOffscreen } };
}

test('integer mode: background fill, smoothing off, single upscaled draw', () => {
  const { ctx, offscreens, options } = makeHarness();
  renderDisplay(ctx, new Uint8Array(2048), LAYOUT, 'integer', options);
  assert.equal(ctx.calls[0].op, 'fillRect');
  assert.equal(ctx.calls[0].fillStyle, BACKGROUND_COLOR);
  assert.deepEqual(ctx.calls[0].args, [0, 0, LAYOUT.width, LAYOUT.height]);
  const draws = ctx.calls.filter((c) => c.op === 'drawImage');
  assert.equal(draws.length, 1);
  assert.equal(draws[0].smoothing, false);
  assert.equal(draws[0].args[3], LAYOUT.width);
  assert.equal(draws[0].args[4], LAYOUT.height);
  assert.equal(offscreens.length, 1);
  assert.equal(offscreens[0].width, 64);
  assert.equal(offscreens[0].height, 32);
});

test('smooth mode: nearest-neighbor intermediate, then smooth final draw', () => {
  const { ctx, offscreens, options } = makeHarness();
  renderDisplay(ctx, new Uint8Array(2048), LAYOUT, 'smooth', options);
  // Stage 2 happens on the main context: one smooth draw to the final rect.
  const mainDraws = ctx.calls.filter((c) => c.op === 'drawImage');
  assert.equal(mainDraws.length, 1);
  assert.equal(mainDraws[0].smoothing, true);
  assert.equal(mainDraws[0].args[3], LAYOUT.width);
  assert.equal(mainDraws[0].args[4], LAYOUT.height);
  assert.equal(offscreens.length, 2);
  assert.equal(offscreens[0].width, 64);
  assert.equal(offscreens[0].height, 32);
  // Stage 1 happens on the intermediate context: nearest-neighbor to 256x128.
  assert.equal(offscreens[1].width, 256);
  assert.equal(offscreens[1].height, 128);
  const midDraws = offscreens[1].rec.calls.filter((c) => c.op === 'drawImage');
  assert.equal(midDraws.length, 1);
  assert.equal(midDraws[0].smoothing, false);
  assert.equal(midDraws[0].args[3], 256);
  assert.equal(midDraws[0].args[4], 128);
  assert.equal(offscreens[1].rec.imageSmoothingEnabled, false);
});

test('a single lit pixel lands at the right source index', () => {
  const { ctx, offscreens, options } = makeHarness();
  const display = new Uint8Array(2048);
  display[5 * 64 + 3] = 1;
  renderDisplay(ctx, display, LAYOUT, 'integer', options);
  const put = offscreens[0].rec.calls.find((c) => c.op === 'putImageData');
  assert.ok(put, 'no putImageData on the 64x32 source');
  const data = put.image.data;
  assert.equal(data.length, 64 * 32 * 4);
  assert.equal(data[(5 * 64 + 3) * 4], 240);
  let litCount = 0;
  for (let i = 0; i < 2048; i += 1) {
    if (data[i * 4] === 240) litCount += 1;
  }
  assert.equal(litCount, 1);
});

test('all-zero display paints only background-colored pixels', () => {
  const { ctx, offscreens, options } = makeHarness();
  renderDisplay(ctx, new Uint8Array(2048), LAYOUT, 'integer', options);
  const put = offscreens[0].rec.calls.find((c) => c.op === 'putImageData');
  const data = put.image.data;
  for (let i = 0; i < 2048; i += 1) {
    assert.equal(data[i * 4], 16);
    assert.equal(data[i * 4 + 1], 16);
    assert.equal(data[i * 4 + 2], 16);
    assert.equal(data[i * 4 + 3], 255);
  }
});
