import { test } from 'node:test';
import assert from 'node:assert/strict';
import { DEFAULT_SETTINGS, PANEL_IDS, validateSettings, SettingsStore } from '../js/settings.js';

const STORAGE_KEY = 'qwenchip8web.settings';

function makeStorage(initial = {}) {
  const map = new Map(Object.entries(initial));
  return {
    getItem: (key) => (map.has(key) ? map.get(key) : null),
    setItem: (key, value) => map.set(key, String(value)),
    removeItem: (key) => map.delete(key),
    map,
  };
}

test('load returns validated defaults for missing storage', () => {
  const store = new SettingsStore(makeStorage());
  assert.deepEqual(store.load(), DEFAULT_SETTINGS);
  assert.deepEqual(store.load().panelsOpen, PANEL_IDS);
});

test('round trip preserves valid settings across "restarts"', () => {
  const storage = makeStorage();
  new SettingsStore(storage).save({ speed: 2.5, scalingMode: 'smooth' });
  const loaded = new SettingsStore(storage).load();
  assert.equal(loaded.speed, 2.5);
  assert.equal(loaded.scalingMode, 'smooth');
  assert.equal(loaded.tickRateHz, 60);
  assert.equal(loaded.spriteWrapY, false);
});

test('corrupt stored JSON falls back to defaults without crashing', () => {
  const store = new SettingsStore(makeStorage({ [STORAGE_KEY]: '{{{' }));
  assert.deepEqual(store.load(), DEFAULT_SETTINGS);
  const wrongShape = new SettingsStore(makeStorage({ [STORAGE_KEY]: '"a string"' }));
  assert.deepEqual(wrongShape.load(), DEFAULT_SETTINGS);
});

test('invalid fields fall back individually; valid fields persist', () => {
  const store = new SettingsStore(makeStorage());
  const result = store.save({ tickRateHz: 1000, speed: 3 });
  assert.equal(result.ok, false);
  assert.equal(result.settings.tickRateHz, 60);
  assert.equal(result.settings.speed, 3);
  const loaded = store.load();
  assert.equal(loaded.tickRateHz, 60);
  assert.equal(loaded.speed, 3);
});

test('invalid scaling mode and non-boolean wrap fall back', () => {
  const store = new SettingsStore(makeStorage());
  const result = store.save({ scalingMode: 'neon', spriteWrapY: 'yes' });
  assert.equal(result.ok, false);
  assert.equal(result.settings.scalingMode, 'integer');
  assert.equal(result.settings.spriteWrapY, false);
});

test('panelsOpen keeps known ids in order and drops unknown ones', () => {
  const store = new SettingsStore(makeStorage());
  const result = store.save({ panelsOpen: ['stack', 'nope', 'registers', 'stack'] });
  assert.deepEqual(result.settings.panelsOpen, ['stack', 'registers']);
  assert.deepEqual(store.load().panelsOpen, ['stack', 'registers']);
});

test('save merges over the current settings, not just defaults', () => {
  const storage = makeStorage();
  new SettingsStore(storage).save({ speed: 2.5 });
  const result = new SettingsStore(storage).save({ scalingMode: 'smooth' });
  assert.equal(result.settings.speed, 2.5);
  assert.equal(result.settings.scalingMode, 'smooth');
});

test('validateSettings merges over defaults', () => {
  const settings = validateSettings({ speed: 0.1, tickRateHz: 240 });
  assert.equal(settings.speed, 0.1);
  assert.equal(settings.tickRateHz, 240);
  assert.deepEqual(settings.panelsOpen, PANEL_IDS);
  assert.deepEqual(validateSettings({}), DEFAULT_SETTINGS);
  assert.deepEqual(validateSettings({ speed: 'nope' }), DEFAULT_SETTINGS);
});

test('clear removes stored settings', () => {
  const storage = makeStorage();
  const store = new SettingsStore(storage);
  store.save({ speed: 2 });
  store.clear();
  assert.deepEqual(store.load(), DEFAULT_SETTINGS);
});

test('displaySizePct round-trips and rejects out-of-range values', () => {
  const store = new SettingsStore(makeStorage());
  assert.equal(store.load().displaySizePct, 100);
  assert.equal(store.save({ displaySizePct: 50 }).settings.displaySizePct, 50);
  assert.equal(store.load().displaySizePct, 50);
  // Invalid values keep the current stored value (50), not the default.
  assert.equal(store.save({ displaySizePct: 10 }).settings.displaySizePct, 50);
  assert.equal(store.save({ displaySizePct: 150 }).settings.displaySizePct, 50);
  assert.equal(store.save({ displaySizePct: 50.5 }).settings.displaySizePct, 50);
  assert.equal(store.load().displaySizePct, 50);
});

test('invalid save keeps the previously stored valid value', () => {
  const store = new SettingsStore(makeStorage());
  store.save({ speed: 3.5 });
  const result = store.save({ speed: 999 });
  assert.equal(result.ok, false);
  assert.equal(result.settings.speed, 3.5);
  assert.equal(store.load().speed, 3.5);
});

test('non-numeric speed/tick values are rejected, not coerced', () => {
  const store = new SettingsStore(makeStorage());
  store.save({ speed: 2, tickRateHz: 120 });
  assert.equal(store.save({ speed: true }).ok, false);
  assert.equal(store.load().speed, 2);
  assert.equal(store.save({ speed: '3' }).ok, false);
  assert.equal(store.load().speed, 2);
  assert.equal(store.save({ tickRateHz: '120' }).ok, false);
  assert.equal(store.load().tickRateHz, 120);
});
