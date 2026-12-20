// js/panels/stack.js — the 16-level call stack with the stack-pointer
// indicator (debugger-ui spec: read-only live view).

import { formatHex } from '../util.js';

const STACK_SIZE = 16;

export function createStackPanel({ rootEl, bridge }) {
  const list = document.createElement('ol');
  list.className = 'stack';
  const rows = [];
  for (let i = 0; i < STACK_SIZE; i += 1) {
    const li = document.createElement('li');
    list.appendChild(li);
    rows.push(li);
  }
  const spLabel = document.createElement('div');
  spLabel.className = 'sp-indicator';
  rootEl.appendChild(list);
  rootEl.appendChild(spLabel);

  function refresh() {
    const stack = bridge.stack;
    const sp = bridge.sp;
    rows.forEach((li, i) => {
      li.textContent = i < sp ? formatHex(stack[i], 4) : '·';
      li.classList.toggle('sp', i === sp);
    });
    spLabel.textContent = `SP = ${sp}`;
  }

  return { refresh };
}
