// js/keyboard.js — QWERTY → CHIP-8 hex keypad mapping and a repeat-stable
// press/release tracker. Mapping is by physical key code (event.code), so
// Shift/Ctrl change the decoded text but never the mapping (same semantics
// as the desktop's Qt physical codes). No DOM access; unit-tested in
// web-tests/keyboard.test.mjs.

/**
 * The sixteen physical-keypad mappings, keyed by event.code
 * (requirements §5.4; identical to QwenChip8's KEY_MAP).
 */
export const KEY_MAP = {
  Digit1: 0x1,
  Digit2: 0x2,
  Digit3: 0x3,
  Digit4: 0xc,
  KeyQ: 0x4,
  KeyW: 0x5,
  KeyE: 0x6,
  KeyR: 0xd,
  KeyA: 0x7,
  KeyS: 0x8,
  KeyD: 0x9,
  KeyF: 0xe,
  KeyZ: 0xa,
  KeyX: 0x0,
  KeyC: 0xb,
  KeyV: 0xf,
};

/** The CHIP-8 hex keypad value for a physical key code, or null. */
export function hexKeyForCode(code) {
  return Object.prototype.hasOwnProperty.call(KEY_MAP, code) ? KEY_MAP[code] : null;
}

/**
 * Tracks held gameplay keys so browser auto-repeat (repeated keydown events
 * while a key is held) never flickers the machine's key state: a repeat of an
 * already-held code is ignored, and releaseAll() drops everything when focus
 * is lost.
 */
export class KeyTracker {
  #pressed = new Map();

  /**
   * Register a keydown. Returns { handled, repeatIgnored }: repeats of a held
   * code are ignored (repeatIgnored true); unmapped codes are not handled.
   */
  press(code, opts = {}) {
    if (this.#pressed.has(code)) {
      return { handled: false, repeatIgnored: true };
    }
    const hexKey = hexKeyForCode(code);
    if (hexKey === null) {
      return { handled: false, repeatIgnored: false };
    }
    this.#pressed.set(code, hexKey);
    return { handled: true, repeatIgnored: opts.repeat === true };
  }

  /** Register a keyup. Returns { handled } (unknown codes are not handled). */
  release(code) {
    if (!this.#pressed.has(code)) {
      return { handled: false };
    }
    this.#pressed.delete(code);
    return { handled: true };
  }

  /** Release every held key (focus loss); returns the count released. */
  releaseAll() {
    const count = this.#pressed.size;
    this.#pressed.clear();
    return count;
  }

  /** The physical codes currently held, in press order. */
  pressedCodes() {
    return [...this.#pressed.keys()];
  }
}

/**
 * True when keyboard events should go to a debugger control instead of the
 * gameplay keypad (spec keyboard-input: "gameplay keyboard isolation").
 * Accepts element-like objects (tagName / isContentEditable), so it is
 * unit-testable without a DOM.
 */
export function isTypingTarget(el) {
  if (!el || typeof el !== 'object') return false;
  const tag = typeof el.tagName === 'string' ? el.tagName.toUpperCase() : '';
  if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT') return true;
  return el.isContentEditable === true;
}
