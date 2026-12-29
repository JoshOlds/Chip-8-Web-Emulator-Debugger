// js/settings.js — settings persistence in localStorage with per-field
// validation and corruption fallback (settings-persistence spec).
//
// Validation bounds mirror the core's bounds (machine.py speed and tick
// limits); the machine re-validates at apply time, so the mirror cannot
// silently drift into a wrong effective speed. Storage is injected, so
// tests use a fake and the app uses localStorage.

export const PANEL_IDS = [
  'registers',
  'memory',
  'disassembly',
  'stack',
  'timers-keys',
  'breakpoints',
  'watchpoints',
];

export const DEFAULT_SETTINGS = Object.freeze({
  speed: 1.0,
  scalingMode: 'integer',
  tickRateHz: 60,
  spriteWrapY: false,
  displaySizePct: 100,
  panelsOpen: [...PANEL_IDS],
});

const STORAGE_KEY = 'qwenchip8web.settings';

const MIN_SPEED = 0.1;
const MAX_SPEED = 100;
const MIN_TICK_RATE_HZ = 30;
const MAX_TICK_RATE_HZ = 240;
const MIN_DISPLAY_SIZE_PCT = 25;
const MAX_DISPLAY_SIZE_PCT = 100;
const SCALING_MODES = ['integer', 'smooth'];

function freshDefaults() {
  return { ...DEFAULT_SETTINGS, panelsOpen: [...DEFAULT_SETTINGS.panelsOpen] };
}

// Per-field validation: an invalid field falls back to the base value
// individually (defaults for load/validateSettings, the current stored
// settings for save — so a bad input never destroys a valid stored value);
// nothing is rejected wholesale. `ok` reports whether every provided field
// was valid (the UI can surface a gentle note when false).
function validateWithOk(partial, base = freshDefaults()) {
  const settings = { ...base, panelsOpen: [...base.panelsOpen] };
  let ok = true;
  if (partial && typeof partial === 'object' && !Array.isArray(partial)) {
    if (partial.speed !== undefined) {
      // Strict numeric type: bools and strings are rejected, matching the
      // core's validators (Number(true) === 1 must not silently apply).
      if (
        typeof partial.speed === 'number' &&
        Number.isFinite(partial.speed) &&
        partial.speed >= MIN_SPEED &&
        partial.speed <= MAX_SPEED
      ) {
        settings.speed = partial.speed;
      } else {
        ok = false;
      }
    }
    if (partial.scalingMode !== undefined) {
      if (SCALING_MODES.includes(partial.scalingMode)) {
        settings.scalingMode = partial.scalingMode;
      } else {
        ok = false;
      }
    }
    if (partial.tickRateHz !== undefined) {
      if (
        typeof partial.tickRateHz === 'number' &&
        Number.isInteger(partial.tickRateHz) &&
        partial.tickRateHz >= MIN_TICK_RATE_HZ &&
        partial.tickRateHz <= MAX_TICK_RATE_HZ
      ) {
        settings.tickRateHz = partial.tickRateHz;
      } else {
        ok = false;
      }
    }
    if (partial.spriteWrapY !== undefined) {
      if (typeof partial.spriteWrapY === 'boolean') {
        settings.spriteWrapY = partial.spriteWrapY;
      } else {
        ok = false;
      }
    }
    if (partial.displaySizePct !== undefined) {
      if (
        typeof partial.displaySizePct === 'number' &&
        Number.isInteger(partial.displaySizePct) &&
        partial.displaySizePct >= MIN_DISPLAY_SIZE_PCT &&
        partial.displaySizePct <= MAX_DISPLAY_SIZE_PCT
      ) {
        settings.displaySizePct = partial.displaySizePct;
      } else {
        ok = false;
      }
    }
    if (partial.panelsOpen !== undefined) {
      if (Array.isArray(partial.panelsOpen)) {
        const known = partial.panelsOpen.filter((id) => PANEL_IDS.includes(id));
        settings.panelsOpen = [...new Set(known)];
      } else {
        ok = false;
      }
    }
  }
  return { ok, settings };
}

/** Merge a partial settings object over the defaults, field by field. */
export function validateSettings(partial = {}) {
  return validateWithOk(partial).settings;
}

/**
 * Settings store over any { getItem, setItem, removeItem } storage object
 * (localStorage in the browser). Missing or corrupt data falls back to
 * validated defaults — never a crash.
 */
export class SettingsStore {
  #storage;

  constructor(storage) {
    this.#storage = storage;
  }

  /** The current effective settings (validated). */
  load() {
    let raw = null;
    try {
      raw = this.#storage.getItem(STORAGE_KEY);
    } catch {
      raw = null;
    }
    if (raw === null || raw === undefined) {
      return freshDefaults();
    }
    let parsed;
    try {
      parsed = JSON.parse(raw);
    } catch {
      return freshDefaults();
    }
    if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) {
      return freshDefaults();
    }
    return validateSettings(parsed);
  }

  /**
   * Merge `partial` over the current settings, validate per field, persist,
   * and return { ok, settings }. `ok` is false when any provided field was
   * invalid; invalid fields keep their current stored value instead of
   * resetting to a default. The merged-valid result is always persisted.
   */
  save(partial) {
    const current = this.load();
    const merged = { ...current, ...(partial && typeof partial === 'object' ? partial : {}) };
    const { ok, settings } = validateWithOk(merged, current);
    try {
      this.#storage.setItem(STORAGE_KEY, JSON.stringify(settings));
    } catch {
      // Storage full/unavailable: settings still apply this session.
    }
    return { ok, settings };
  }

  clear() {
    try {
      this.#storage.removeItem(STORAGE_KEY);
    } catch {
      // Ignore.
    }
  }
}
