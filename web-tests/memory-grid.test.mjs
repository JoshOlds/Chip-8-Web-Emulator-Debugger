import { test } from 'node:test';
import assert from 'node:assert/strict';
import { PAGE_SIZE, pageStart, pageRange, buildRows } from '../js/panels/memory-grid.js';

test('pageStart floors an address to its 256-byte page', () => {
  assert.equal(pageStart(0x000), 0x000);
  assert.equal(pageStart(0x100), 0x100);
  assert.equal(pageStart(0x2f3), 0x200);
  assert.equal(pageStart(0xfff), 0xf00);
});

test('pageRange clamps the final page to 0xFFF', () => {
  assert.deepEqual(pageRange(0x200), { start: 0x200, end: 0x2ff });
  assert.deepEqual(pageRange(0xf00), { start: 0xf00, end: 0xfff });
});

test('buildRows yields address/value entries for a full page window', () => {
  const bytes = new Uint8Array(PAGE_SIZE);
  bytes[5] = 0xab;
  const rows = buildRows(bytes, 0x200);
  assert.equal(rows.length, PAGE_SIZE);
  assert.deepEqual(rows[0], { address: 0x200, value: 0 });
  assert.deepEqual(rows[5], { address: 0x205, value: 0xab });
  assert.deepEqual(rows[255], { address: 0x2ff, value: 0 });
});

test('buildRows handles a short tail window', () => {
  const rows = buildRows(new Uint8Array([1, 2, 3]), 0xffd);
  assert.deepEqual(rows, [
    { address: 0xffd, value: 1 },
    { address: 0xffe, value: 2 },
    { address: 0xfff, value: 3 },
  ]);
});
