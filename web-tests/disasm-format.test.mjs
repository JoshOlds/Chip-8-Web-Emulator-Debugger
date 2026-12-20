import { test } from 'node:test';
import assert from 'node:assert/strict';
import { formatRow, Selection } from '../js/panels/disasm-format.js';

test('formatRow marks the PC row and breakpoint rows', () => {
  const entry = { address: 0x210, opcode: 0x2310, text: 'CALL 0x310', isDefined: true };
  const row = formatRow(entry, { pc: 0x210, breakpoints: [0x210] });
  assert.equal(row.addressText, '210');
  assert.equal(row.text, 'CALL 0x310');
  assert.equal(row.isPc, true);
  assert.equal(row.hasBreakpoint, true);
  assert.equal(row.isDefined, true);
});

test('formatRow: a PC elsewhere highlights nothing', () => {
  const entry = { address: 0x210, text: 'LD V1, 0x05', isDefined: true };
  const row = formatRow(entry, { pc: 0x211, breakpoints: [] });
  assert.equal(row.isPc, false);
  assert.equal(row.hasBreakpoint, false);
  assert.equal(row.addressText, '210');
});

test('formatRow: odd-PC alignment keeps rows at their own addresses', () => {
  // The window preserves center parity, so an odd PC yields odd-aligned rows;
  // each row is still compared against the PC exactly.
  const entry = { address: 0x201, text: 'X', isDefined: true };
  const row = formatRow(entry, { pc: 0x201, breakpoints: [0x203] });
  assert.equal(row.isPc, true);
  assert.equal(row.hasBreakpoint, false);
});

test('Selection tracks the selected address', () => {
  const sel = new Selection();
  assert.equal(sel.selected, null);
  sel.select(0x204);
  assert.equal(sel.selected, 0x204);
  sel.select(0x206);
  assert.equal(sel.selected, 0x206);
  sel.clear();
  assert.equal(sel.selected, null);
});
