import { test } from 'node:test';
import assert from 'node:assert/strict';
import { RefreshGate } from '../js/throttle.js';

test('gate refreshes on first call, then only after the interval elapses', () => {
  const gate = new RefreshGate(100);
  assert.equal(gate.shouldRefresh(0, true), true);
  assert.equal(gate.shouldRefresh(50, true), false);
  assert.equal(gate.shouldRefresh(100, true), true);
  assert.equal(gate.shouldRefresh(150, true), false);
  assert.equal(gate.shouldRefresh(200, true), true);
});

test('force makes the next refresh immediate, once', () => {
  const gate = new RefreshGate(100);
  gate.shouldRefresh(0, true);
  gate.shouldRefresh(10, true);
  gate.force();
  assert.equal(gate.shouldRefresh(20, true), true);
  assert.equal(gate.shouldRefresh(30, true), false);
});

test('force does not leak through a non-running call', () => {
  const gate = new RefreshGate(100);
  gate.shouldRefresh(0, true);
  gate.force();
  assert.equal(gate.shouldRefresh(10, false), true); // consumes the force
  assert.equal(gate.shouldRefresh(20, true), false); // throttled again
});

test('non-running callers refresh every tick regardless of the interval', () => {
  const gate = new RefreshGate(100);
  assert.equal(gate.shouldRefresh(0, false), true);
  assert.equal(gate.shouldRefresh(1, false), true);
  assert.equal(gate.shouldRefresh(2, false), true);
});
