// js/panels/disasm-format.js — row formatting and instruction selection for
// the disassembly view. Pure logic; unit-tested in web-tests/disasm-format.test.mjs.

import { formatHex } from '../util.js';

/**
 * Format one decoded instruction row for display: address text, listing text,
 * PC highlight, breakpoint mark, and defined/undefined flag.
 */
export function formatRow(entry, { pc, breakpoints }) {
  return {
    addressText: formatHex(entry.address, 3),
    text: entry.text,
    isPc: entry.address === pc,
    hasBreakpoint: breakpoints.includes(entry.address),
    isDefined: entry.isDefined,
  };
}

/** Tracks the instruction the explanation pane is showing (sticky selection). */
export class Selection {
  #selected = null;

  select(address) {
    this.#selected = address;
  }

  clear() {
    this.#selected = null;
  }

  get selected() {
    return this.#selected;
  }
}
