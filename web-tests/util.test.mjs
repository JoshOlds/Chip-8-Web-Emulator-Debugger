import { test } from 'node:test';
import assert from 'node:assert/strict';
import { formatHex, parseHex, parseByte, clampInt } from '../js/util.js';

test('formatHex pads and uppercases', () => {
  assert.equal(formatHex(0x3f, 2), '3F');
  assert.equal(formatHex(0x5, 3), '005');
  assert.equal(formatHex(0x210, 3), '210');
});

test('parseHex accepts optional 0x prefix, any case, surrounding whitespace', () => {
  assert.equal(parseHex('0x1f').value, 31);
  assert.equal(parseHex(' 0X0040 ').value, 64);
  assert.equal(parseHex('ff').value, 255);
});

test('parseHex rejects empty and non-hex input', () => {
  assert.equal(parseHex('zz').ok, false);
  assert.equal(parseHex('').ok, false);
  assert.equal(parseHex('0x').ok, false);
  assert.equal(parseHex('  ').ok, false);
});

test('parseByte enforces the 0x00-0xFF range', () => {
  assert.equal(parseByte('0x100').ok, false);
  assert.equal(parseByte('FF').value, 255);
  assert.equal(parseByte('00').value, 0);
});

test('clampInt bounds values', () => {
  assert.equal(clampInt(5, 0, 3), 3);
  assert.equal(clampInt(-1, 0, 3), 0);
  assert.equal(clampInt(2, 0, 3), 2);
});
