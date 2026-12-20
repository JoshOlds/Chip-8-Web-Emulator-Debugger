// js/panels/watch-target.js — watchpoint target parsing and display. Pure
// logic; unit-tested in web-tests/watch-target.test.mjs.

const V_MAX = 15;
const RAM_MAX = 0xfff;

/**
 * Parse a watch target from user input: 'V0'–'VF' (case-insensitive) →
 * V-register; 'I' → index register; a hex address 0x000–0xFFF (0x prefix
 * optional) → RAM byte. Anything else → { ok: false }.
 */
export function parseWatchTarget(input) {
  if (typeof input !== 'string') return { ok: false };
  const trimmed = input.trim();
  if (trimmed === '') return { ok: false };
  const upper = trimmed.toUpperCase();

  if (upper === 'I') {
    return { ok: true, target: { kind: 'index_register', index: 0 } };
  }
  if (/^V[0-9A-F]$/.test(upper)) {
    const index = parseInt(upper[1], 16);
    if (index > V_MAX) return { ok: false };
    return { ok: true, target: { kind: 'v_register', index } };
  }

  const body = upper.startsWith('0X') ? upper.slice(2) : upper;
  if (/^[0-9A-F]+$/.test(body)) {
    const value = parseInt(body, 16);
    if (value > RAM_MAX) return { ok: false };
    return { ok: true, target: { kind: 'memory', index: value } };
  }
  return { ok: false };
}

/** Display form of a watch target: 'V3', 'I', or '0x2F0'. */
export function describeTarget(target) {
  if (target.kind === 'v_register') {
    return `V${target.index.toString(16).toUpperCase()}`;
  }
  if (target.kind === 'index_register') {
    return 'I';
  }
  return `0x${target.index.toString(16).toUpperCase().padStart(3, '0')}`;
}
