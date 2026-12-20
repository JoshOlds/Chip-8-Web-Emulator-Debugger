import { test } from 'node:test';
import assert from 'node:assert/strict';
import { PanelRegistry } from '../js/panels.js';

const IDS = ['registers', 'memory', 'disassembly'];

function makeRegistry(extra = {}) {
  const changes = [];
  const registry = new PanelRegistry({
    onChange: () => changes.push(true),
    deps: {},
    ...extra,
  });
  const created = [];
  for (const id of IDS) {
    registry.register({
      id,
      title: id,
      create: ({ rootEl }) => {
        created.push({ id, rootEl });
        return { refresh() {} };
      },
    });
  }
  return { registry, changes, created };
}

test('register creates every panel and reports ids in registration order', () => {
  const { registry, created } = makeRegistry();
  assert.deepEqual(registry.allIds(), IDS);
  assert.equal(created.length, 3);
});

test('open/close/toggle mutate open state and fire onChange on real changes', () => {
  const { registry, changes } = makeRegistry();
  registry.open('registers');
  assert.equal(registry.isOpen('registers'), true);
  assert.equal(registry.order().includes('registers'), true);
  registry.close('registers');
  assert.equal(registry.isOpen('registers'), false);
  registry.toggle('memory');
  assert.equal(registry.isOpen('memory'), true);
  const before = changes.length;
  registry.open('memory'); // already open: no change, no callback
  assert.equal(changes.length, before);
  assert.ok(before >= 3);
});

test('snapshot and restore round-trip the open set and layout order', () => {
  const { registry } = makeRegistry();
  registry.open('disassembly');
  registry.open('registers');
  const snapshot = registry.snapshot();
  assert.deepEqual(snapshot, ['registers', 'disassembly']); // layout order, not insertion order

  const fresh = new PanelRegistry({ deps: {} });
  for (const id of IDS) {
    fresh.register({ id, title: id, create: () => ({ refresh() {} }) });
  }
  fresh.restore(snapshot);
  assert.deepEqual(fresh.order(), snapshot);
  assert.deepEqual(fresh.allIds(), ['registers', 'disassembly', 'memory']);
});

test('restore ignores unknown ids', () => {
  const { registry } = makeRegistry();
  registry.restore(['registers', 'nope']);
  assert.deepEqual(registry.order(), ['registers']);
  assert.equal(registry.isOpen('nope'), false);
  assert.deepEqual(registry.allIds(), ['registers', 'memory', 'disassembly']);
});

test('restore puts open panels first in the saved order', () => {
  const { registry } = makeRegistry();
  registry.restore(['disassembly', 'registers']);
  assert.deepEqual(registry.order(), ['disassembly', 'registers']);
  assert.deepEqual(registry.allIds(), ['disassembly', 'registers', 'memory']);
});

test('restore of an empty list closes everything', () => {
  const { registry } = makeRegistry();
  registry.open('registers');
  registry.restore([]);
  assert.deepEqual(registry.order(), []);
  assert.equal(registry.isOpen('registers'), false);
});

test('refreshAll refreshes open panels only', () => {
  const refreshed = [];
  const registry = new PanelRegistry({ deps: {} });
  registry.register({ id: 'a', title: 'a', create: () => ({ refresh: () => refreshed.push('a') }) });
  registry.register({ id: 'b', title: 'b', create: () => ({ refresh: () => refreshed.push('b') }) });
  registry.open('a');
  registry.refreshAll();
  assert.deepEqual(refreshed, ['a']);
});

test('with a container, sections are created, ordered, and hidden by open state', () => {
  // A DOM-like fake: appendChild moves existing nodes, like a real container.
  const container = {
    children: [],
    appendChild(node) {
      const idx = this.children.indexOf(node);
      if (idx >= 0) this.children.splice(idx, 1);
      this.children.push(node);
    },
  };
  const fakeCreateElement = (tag) => ({
    tagName: tag.toUpperCase(),
    dataset: {},
    hidden: false,
    appendChild() {},
    setAttribute() {},
    addEventListener() {},
    classList: { add() {}, remove() {}, toggle() {} },
  });
  const registry = new PanelRegistry({ container, deps: {}, createElement: fakeCreateElement });
  registry.register({ id: 'a', title: 'A', create: () => ({ refresh() {} }) });
  registry.register({ id: 'b', title: 'B', create: () => ({ refresh() {} }) });
  assert.equal(container.children.length, 2);

  registry.restore(['b']);
  registry.render();
  assert.deepEqual(
    container.children.map((node) => node.dataset.panel),
    ['b', 'a'],
  );
  assert.equal(container.children[0].hidden, false); // b is open
  assert.equal(container.children[1].hidden, true); // a is closed
});
