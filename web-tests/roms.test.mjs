import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { parseManifest, RomLoadFlow } from '../js/roms.js';

test('parseManifest filters to supported extensions and sorts by file', () => {
  const json = JSON.stringify({
    roms: [
      { name: 'Zeta', file: 'zeta.ch8', size: 10, sha256: 'aa' },
      { name: 'README', file: 'README.md', size: 5, sha256: 'bb' },
      { name: 'Alpha', file: 'alpha.rom', size: 20, sha256: 'cc' },
      { name: 'notes', file: 'notes.txt', size: 1, sha256: 'dd' },
    ],
  });
  const result = parseManifest(json);
  assert.equal(result.ok, true);
  assert.deepEqual(
    result.entries.map((entry) => entry.file),
    ['alpha.rom', 'zeta.ch8'],
  );
});

test('parseManifest rejects malformed JSON and wrong shape', () => {
  assert.equal(parseManifest('not json').ok, false);
  assert.equal(parseManifest('{"roms": "nope"}').ok, false);
  assert.equal(parseManifest('{}').ok, false);
});

test('the bundled roms.json manifest parses with real entries', () => {
  const text = readFileSync(new URL('../roms/roms.json', import.meta.url), 'utf8');
  const result = parseManifest(text);
  assert.equal(result.ok, true);
  assert.ok(result.entries.length > 0);
  assert.ok(
    result.entries.every(
      (entry) => typeof entry.file === 'string' && entry.size >= 0 && typeof entry.sha256 === 'string',
    ),
  );
});

test('RomLoadFlow keeps the previous ROM on every failure', () => {
  let loaded = null;
  const flow = new RomLoadFlow((name, bytes) => {
    if (bytes.length === 0) {
      const err = new Error('ROM is empty');
      err.kind = 'rom';
      throw err;
    }
    if (bytes.length > 3584) {
      const err = new Error('ROM is 4000 bytes; maximum is 3584 bytes (loads at 0x200-0xFFF)');
      err.kind = 'rom';
      throw err;
    }
    loaded = { name, bytes };
  });

  const good = new Uint8Array([1, 2, 3]);
  assert.deepEqual(flow.load('good.ch8', good), { ok: true });
  assert.equal(flow.current.name, 'good.ch8');
  assert.deepEqual(loaded, { name: 'good.ch8', bytes: good });

  const empty = flow.load('empty.ch8', new Uint8Array(0));
  assert.equal(empty.ok, false);
  assert.equal(empty.error, 'empty');
  assert.equal(flow.current.name, 'good.ch8');

  const oversized = flow.load('big.ch8', new Uint8Array(4000));
  assert.equal(oversized.ok, false);
  assert.equal(oversized.error, 'oversized');
  assert.equal(flow.current.name, 'good.ch8');
});

test('RomLoadFlow classifies read failures as unreadable', () => {
  const flow = new RomLoadFlow(() => {
    throw new TypeError('fetch failed');
  });
  const result = flow.load('net.ch8', new Uint8Array([1]));
  assert.equal(result.ok, false);
  assert.equal(result.error, 'unreadable');
  assert.equal(flow.current, null);
});
