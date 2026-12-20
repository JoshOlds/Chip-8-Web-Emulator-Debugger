import { test } from 'node:test';
import assert from 'node:assert/strict';
import { computeLayout } from '../js/display-geometry.js';

test('integer scaling uses the largest whole scale that fits', () => {
  assert.deepEqual(computeLayout(800, 600, 'integer'), { width: 768, height: 384, scale: 12 });
  const tiny = computeLayout(100, 100, 'integer');
  assert.equal(tiny.scale, 1);
  assert.equal(tiny.width, 64);
  assert.equal(tiny.height, 32);
});

test('smooth scaling fits a 2:1 rectangle to the box', () => {
  assert.deepEqual(computeLayout(800, 600, 'smooth'), { width: 800, height: 400, scale: 400 / 32 });
  assert.deepEqual(computeLayout(400, 600, 'smooth'), { width: 400, height: 200, scale: 200 / 32 });
});

test('every layout keeps the 2:1 aspect ratio', () => {
  for (const [w, h] of [[800, 600], [100, 100], [400, 600], [640, 320], [1281, 721]]) {
    for (const mode of ['integer', 'smooth']) {
      const layout = computeLayout(w, h, mode);
      assert.equal(layout.width, 2 * layout.height, `${mode} at ${w}x${h}`);
    }
  }
});

test('integer scaling at a fraction floors the base scale', () => {
  assert.deepEqual(computeLayout(800, 600, 'integer', 0.5), { width: 384, height: 192, scale: 6 });
  assert.deepEqual(computeLayout(800, 600, 'integer', 1), { width: 768, height: 384, scale: 12 });
  assert.deepEqual(computeLayout(800, 600, 'integer'), { width: 768, height: 384, scale: 12 });
});

test('smooth scaling at a fraction scales the fitted rectangle', () => {
  assert.deepEqual(computeLayout(800, 600, 'smooth', 0.5), { width: 400, height: 200, scale: 200 / 32 });
  assert.deepEqual(computeLayout(800, 600, 'smooth'), { width: 800, height: 400, scale: 400 / 32 });
});

test('size fractions clamp to the supported range', () => {
  assert.deepEqual(computeLayout(800, 600, 'integer', 0.1), computeLayout(800, 600, 'integer', 0.25));
  assert.deepEqual(computeLayout(800, 600, 'smooth', 2), computeLayout(800, 600, 'smooth', 1));
  assert.equal(computeLayout(800, 600, 'integer', 0.25).scale, 3);
});
