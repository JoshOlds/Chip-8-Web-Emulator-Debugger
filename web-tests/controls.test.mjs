import { test } from 'node:test';
import assert from 'node:assert/strict';
import { buttonStates, SpeedBinding } from '../js/controls.js';

test('buttonStates: no ROM disables every control', () => {
  assert.deepEqual(buttonStates({ hasRom: false, state: 'paused' }), {
    run: false,
    pause: false,
    reset: false,
    step: false,
  });
  assert.deepEqual(buttonStates({ hasRom: false, state: 'running' }), {
    run: false,
    pause: false,
    reset: false,
    step: false,
  });
});

test('buttonStates: paused with ROM enables run, reset, and step', () => {
  assert.deepEqual(buttonStates({ hasRom: true, state: 'paused' }), {
    run: true,
    pause: false,
    reset: true,
    step: true,
  });
});

test('buttonStates: running with ROM enables pause and reset only', () => {
  assert.deepEqual(buttonStates({ hasRom: true, state: 'running' }), {
    run: false,
    pause: true,
    reset: true,
    step: false,
  });
});

test('SpeedBinding applies valid speeds to the machine', () => {
  const applied = [];
  const binding = new SpeedBinding({ apply: (speed) => applied.push(speed) });
  assert.deepEqual(binding.setFromInput('5'), { ok: true, speed: 5 });
  assert.equal(binding.speed, 5);
  binding.setFromInput(2.5);
  assert.deepEqual(applied, [5, 2.5]);
  assert.equal(binding.speed, 2.5);
});

test('SpeedBinding rejects invalid input without applying or changing speed', () => {
  const applied = [];
  const binding = new SpeedBinding({ apply: (speed) => applied.push(speed) });
  binding.setFromInput('5');
  for (const bad of ['abc', '', '0.05', '101', 'Infinity', -5, Number.NaN, '1e999']) {
    const result = binding.setFromInput(bad);
    assert.equal(result.ok, false, `expected rejection for ${String(bad)}`);
    assert.equal(result.speed, 5, `speed changed on ${String(bad)}`);
  }
  assert.deepEqual(applied, [5]);
});

test('SpeedBinding sync updates the tracked speed without applying', () => {
  const applied = [];
  const binding = new SpeedBinding({ apply: (speed) => applied.push(speed) });
  binding.sync(3);
  assert.equal(binding.speed, 3);
  assert.deepEqual(applied, []);
});
