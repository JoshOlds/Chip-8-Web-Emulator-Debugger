import { test } from 'node:test';
import assert from 'node:assert/strict';
import { KEY_MAP, hexKeyForCode, KeyTracker, isTypingTarget } from '../js/keyboard.js';

test('KEY_MAP has exactly the sixteen physical-keypad entries', () => {
  assert.equal(Object.keys(KEY_MAP).length, 16);
  assert.equal(KEY_MAP['Digit1'], 0x1);
  assert.equal(KEY_MAP['Digit2'], 0x2);
  assert.equal(KEY_MAP['Digit3'], 0x3);
  assert.equal(KEY_MAP['Digit4'], 0xc);
  assert.equal(KEY_MAP['KeyQ'], 0x4);
  assert.equal(KEY_MAP['KeyW'], 0x5);
  assert.equal(KEY_MAP['KeyE'], 0x6);
  assert.equal(KEY_MAP['KeyR'], 0xd);
  assert.equal(KEY_MAP['KeyA'], 0x7);
  assert.equal(KEY_MAP['KeyS'], 0x8);
  assert.equal(KEY_MAP['KeyD'], 0x9);
  assert.equal(KEY_MAP['KeyF'], 0xe);
  assert.equal(KEY_MAP['KeyZ'], 0xa);
  assert.equal(KEY_MAP['KeyX'], 0x0);
  assert.equal(KEY_MAP['KeyC'], 0xb);
  assert.equal(KEY_MAP['KeyV'], 0xf);
});

test('hexKeyForCode maps the standard grid and ignores unmapped keys', () => {
  assert.equal(hexKeyForCode('KeyQ'), 4);
  assert.equal(hexKeyForCode('Digit4'), 0xc);
  assert.equal(hexKeyForCode('KeyZ'), 0xa);
  assert.equal(hexKeyForCode('KeyV'), 0xf);
  assert.equal(hexKeyForCode('KeyJ'), null);
});

test('KeyTracker press records a held key; repeats are ignored', () => {
  const tracker = new KeyTracker();
  assert.deepEqual(tracker.press('KeyQ'), { handled: true, repeatIgnored: false });
  assert.deepEqual(tracker.press('KeyQ', { repeat: true }), { handled: false, repeatIgnored: true });
  assert.deepEqual(tracker.pressedCodes(), ['KeyQ']);
});

test('KeyTracker release handles known and unknown codes', () => {
  const tracker = new KeyTracker();
  tracker.press('KeyQ');
  assert.deepEqual(tracker.release('KeyQ'), { handled: true });
  assert.deepEqual(tracker.release('KeyJ'), { handled: false });
  assert.deepEqual(tracker.release('KeyQ'), { handled: false });
});

test('KeyTracker releaseAll releases every held key and empties the tracker', () => {
  const tracker = new KeyTracker();
  tracker.press('KeyQ');
  tracker.press('Digit1');
  assert.equal(tracker.releaseAll(), 2);
  assert.deepEqual(tracker.pressedCodes(), []);
  assert.equal(tracker.releaseAll(), 0);
});

test('isTypingTarget detects form controls and contenteditable regions', () => {
  assert.equal(isTypingTarget({ tagName: 'INPUT' }), true);
  assert.equal(isTypingTarget({ tagName: 'TEXTAREA' }), true);
  assert.equal(isTypingTarget({ tagName: 'SELECT' }), true);
  assert.equal(isTypingTarget({ tagName: 'DIV', isContentEditable: false }), false);
  assert.equal(isTypingTarget({ tagName: 'DIV', isContentEditable: true }), true);
  assert.equal(isTypingTarget(null), false);
});
