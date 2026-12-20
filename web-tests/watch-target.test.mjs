import { test } from 'node:test';
import assert from 'node:assert/strict';
import { parseWatchTarget, describeTarget } from '../js/panels/watch-target.js';

test('parseWatchTarget accepts V-register names case-insensitively', () => {
  assert.deepEqual(parseWatchTarget('V3'), { ok: true, target: { kind: 'v_register', index: 3 } });
  assert.deepEqual(parseWatchTarget('v3'), { ok: true, target: { kind: 'v_register', index: 3 } });
  assert.deepEqual(parseWatchTarget('VF'), { ok: true, target: { kind: 'v_register', index: 15 } });
  assert.deepEqual(parseWatchTarget('V0'), { ok: true, target: { kind: 'v_register', index: 0 } });
});

test('parseWatchTarget accepts the index register', () => {
  assert.deepEqual(parseWatchTarget('I'), { ok: true, target: { kind: 'index_register', index: 0 } });
  assert.deepEqual(parseWatchTarget('i'), { ok: true, target: { kind: 'index_register', index: 0 } });
});

test('parseWatchTarget accepts hex RAM addresses with and without 0x', () => {
  assert.deepEqual(parseWatchTarget('0x000'), { ok: true, target: { kind: 'memory', index: 0 } });
  assert.deepEqual(parseWatchTarget('0xFFF'), { ok: true, target: { kind: 'memory', index: 4095 } });
  assert.deepEqual(parseWatchTarget('2F0'), { ok: true, target: { kind: 'memory', index: 752 } });
});

test('parseWatchTarget rejects out-of-range and malformed targets', () => {
  assert.equal(parseWatchTarget('V16').ok, false);
  assert.equal(parseWatchTarget('0x1000').ok, false);
  assert.equal(parseWatchTarget('zz').ok, false);
  assert.equal(parseWatchTarget('').ok, false);
  assert.equal(parseWatchTarget('0x').ok, false);
});

test('describeTarget round-trips every kind', () => {
  assert.equal(describeTarget({ kind: 'v_register', index: 3 }), 'V3');
  assert.equal(describeTarget({ kind: 'v_register', index: 15 }), 'VF');
  assert.equal(describeTarget({ kind: 'index_register', index: 0 }), 'I');
  assert.equal(describeTarget({ kind: 'memory', index: 752 }), '0x2F0');
  assert.equal(describeTarget({ kind: 'memory', index: 0 }), '0x000');
});
