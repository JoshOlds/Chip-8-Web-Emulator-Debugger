// js/panels/memory-grid.js — page math for the 4 KB memory view. Pure logic;
// unit-tested in web-tests/memory-grid.test.mjs.

export const PAGE_SIZE = 256;

const RAM_MAX = 0xfff;

/** Floor an address to its 256-byte page start. */
export function pageStart(address) {
  return Math.floor(address / PAGE_SIZE) * PAGE_SIZE;
}

/** The inclusive address range of the page starting at `start`, clamped to RAM. */
export function pageRange(start) {
  return { start, end: Math.min(RAM_MAX, start + PAGE_SIZE - 1) };
}

/**
 * Build { address, value } entries for a page window. `bytes` covers the
 * window starting at `start`; a short window (tail) yields fewer entries.
 */
export function buildRows(bytes, start) {
  const rows = [];
  for (let i = 0; i < bytes.length; i += 1) {
    const address = start + i;
    if (address > RAM_MAX) break;
    rows.push({ address, value: bytes[i] });
  }
  return rows;
}
