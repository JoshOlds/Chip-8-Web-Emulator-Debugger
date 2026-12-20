// js/settings.js — settings persistence in localStorage with per-field
// validation and corruption fallback (settings-persistence spec).
//
// Validation bounds mirror the core settings schema (core/settings.py and
// machine.py speed bounds); the machine re-validates at apply time, so the
// mirror cannot silently drift into a wrong effective speed. Storage is
// injected, so tests use a fake and the app uses localStorage.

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

// Per-field validation: an invalid field falls back to its default
// individually; nothing is rejected wholesale. `ok` reports whether every
// provided field was valid (the UI can surface a gentle note when false).
function validateWithOk(partial) {
  const settings = freshDefaults();
  let ok = true;
  if (partial && typeof partial === 'object' && !Array.isArray(partial)) {
    if (partial.speed !== undefined) {
      const speed = Number(partial.speed);
      if (Number.isFinite(speed) && speed >= MIN_SPEED && speed <= MAX_SPEED) {
        settings.speed = speed;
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
      const hz = Number(partial.tickRateHz);
      if (Number.isInteger(hz) && hz >= MIN_TICK_RATE_HZ && hz <= MAX_TICK_RATE_HZ) {
        settings.tickRateHz = hz;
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
      const pct = Number(partial.displaySizePct);
      if (
        Number.isInteger(pct) &&
        pct >= MIN_DISPLAY_SIZE_PCT &&
        pct <= MAX_DISPLAY_SIZE_PCT
      ) {
        settings.displaySizePct = pct;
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
   * and return { ok, settings }. `ok` is false when any provided field fell
   * back to its default; the merged-valid result is always persisted.
   */
  save(partial) {
    const current = this.load();
    const merged = { ...current, ...(partial && typeof partial === 'object' ? partial : {}) };
    const { ok, settings } = validateWithOk(merged);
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
