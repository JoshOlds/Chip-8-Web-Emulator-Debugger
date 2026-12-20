import { test, mock } from 'node:test';
import assert from 'node:assert/strict';
import { TickScheduler, MIN_TICK_RATE_HZ, MAX_TICK_RATE_HZ } from '../js/tick.js';

test('fire computes elapsed real seconds and calls onTick', () => {
  let clock = 1000;
  const ticks = [];
  const sched = new TickScheduler({ onTick: (dt) => ticks.push(dt), now: () => clock });
  sched.fire(); // first fire establishes the baseline: dt 0, no callback
  assert.deepEqual(ticks, []);
  clock = 1016.6667;
  sched.fire();
  assert.equal(ticks.length, 1);
  assert.ok(Math.abs(ticks[0] - 0.0166667) < 1e-6, `dt was ${ticks[0]}`);
  clock = 1033.3334;
  sched.fire();
  assert.equal(ticks.length, 2);
  assert.ok(Math.abs(ticks[1] - 0.0166667) < 1e-6);
});

test('setTickRate validates the supported integer range', () => {
  const sched = new TickScheduler({ onTick: () => {} });
  sched.setTickRate(MIN_TICK_RATE_HZ);
  assert.equal(sched.tickRateHz, MIN_TICK_RATE_HZ);
  sched.setTickRate(MAX_TICK_RATE_HZ);
  assert.equal(sched.tickRateHz, MAX_TICK_RATE_HZ);
  assert.throws(() => sched.setTickRate(MIN_TICK_RATE_HZ - 1), RangeError);
  assert.throws(() => sched.setTickRate(MAX_TICK_RATE_HZ + 1), RangeError);
  assert.throws(() => sched.setTickRate(60.5), RangeError);
});

test('start fires the interval at the configured rate; stop halts it', () => {
  mock.timers.enable({ apis: ['setInterval'] });
  try {
    let clock = 0;
    const ticks = [];
    const sched = new TickScheduler({ onTick: (dt) => ticks.push(dt), now: () => clock });
    sched.start();
    clock = 1000 / 60;
    mock.timers.tick(17); // 60 Hz period is ~16.67 ms
    assert.equal(ticks.length, 1);
    clock = 2000 / 60;
    mock.timers.tick(17);
    assert.equal(ticks.length, 2);
    sched.stop();
    clock = 3000 / 60;
    mock.timers.tick(17);
    assert.equal(ticks.length, 2);
  } finally {
    mock.timers.reset();
  }
});

test('setTickRate while running adopts the new cadence immediately', () => {
  mock.timers.enable({ apis: ['setInterval'] });
  try {
    let clock = 0;
    const ticks = [];
    const sched = new TickScheduler({ onTick: (dt) => ticks.push(dt), now: () => clock });
    sched.start();
    sched.setTickRate(120);
    assert.equal(sched.tickRateHz, 120);
    // 120 Hz period is ~8.33 ms: a 9 ms advance fires, where 60 Hz would not.
    clock = 1000 / 120;
    mock.timers.tick(9);
    assert.equal(ticks.length, 1);
  } finally {
    mock.timers.reset();
  }
});
