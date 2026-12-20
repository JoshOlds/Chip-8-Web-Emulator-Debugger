// js/util.js — pure formatting/parsing helpers shared by the debugger panels.
// No DOM access; unit-tested in web-tests/util.test.mjs.

/** Uppercase, zero-padded hex string (e.g. formatHex(0x3F, 2) === '3F'). */
export function formatHex(value, digits) {
  return value.toString(16).toUpperCase().padStart(digits, '0');
}

/**
 * Parse a hex string: optional `0x` prefix, case-insensitive, trimmed, hex
 * digits only. Returns { ok: true, value } or { ok: false }. No range
 * enforcement — callers (parseByte, panel validators) add their own bounds.
 */
export function parseHex(input) {
  if (typeof input !== 'string') return { ok: false };
  const trimmed = input.trim();
  if (trimmed === '') return { ok: false };
  const body = trimmed.startsWith('0x') || trimmed.startsWith('0X') ? trimmed.slice(2) : trimmed;
  if (body === '' || !/^[0-9a-fA-F]+$/.test(body)) return { ok: false };
  return { ok: true, value: parseInt(body, 16) };
}

/** parseHex restricted to a single byte (0x00–0xFF). */
export function parseByte(input) {
  const parsed = parseHex(input);
  if (!parsed.ok) return parsed;
  if (parsed.value < 0x00 || parsed.value > 0xff) return { ok: false };
  return parsed;
}

/** Clamp an integer into [min, max]. */
export function clampInt(value, min, max) {
  return Math.min(max, Math.max(min, value));
}
