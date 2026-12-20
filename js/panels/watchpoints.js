// js/panels/watchpoints.js — watchpoint management UI: add targets
// (V0–VF, I, or a RAM address), list them with id/target/live value, remove
// them, and highlight the watchpoints that triggered the latest halt
// (debugger-ui spec).

import { formatHex } from '../util.js';
import { parseWatchTarget, describeTarget } from './watch-target.js';

export function createWatchpointsPanel({ rootEl, bridge, onEdit, onError }) {
  const addForm = document.createElement('div');
  addForm.className = 'wp-add';
  const input = document.createElement('input');
  input.type = 'text';
  input.maxLength = 5;
  input.spellcheck = false;
  input.placeholder = 'V0–VF, I, or addr';
  input.setAttribute('aria-label', 'Watch target');
  const addBtn = document.createElement('button');
  addBtn.type = 'button';
  addBtn.textContent = 'Add';
  addForm.appendChild(input);
  addForm.appendChild(addBtn);

  const list = document.createElement('ul');
  list.className = 'wp-list';
  rootEl.appendChild(addForm);
  rootEl.appendChild(list);

  function addFromInput() {
    const parsed = parseWatchTarget(input.value);
    if (!parsed.ok) {
      onError('Invalid watch target: use V0–VF, I, or 000–FFF');
      return;
    }
    try {
      bridge.addWatchpoint(parsed.target);
      onEdit();
      input.value = '';
    } catch (err) {
      onError(err.message);
    }
  }

  addBtn.addEventListener('click', addFromInput);
  input.addEventListener('keydown', (event) => {
    if (event.key === 'Enter') {
      event.preventDefault();
      addFromInput();
    }
  });

  function currentValue(wp) {
    if (wp.kind === 'v_register') return bridge.vRegisters[wp.index];
    if (wp.kind === 'index_register') return bridge.i;
    return bridge.memoryRead(wp.index);
  }

  function refresh() {
    const triggered = new Set(bridge.triggeredWatchpoints);
    list.replaceChildren();
    for (const wp of bridge.watchpoints) {
      const li = document.createElement('li');
      if (triggered.has(wp.id)) li.classList.add('triggered');
      const span = document.createElement('span');
      const digits = wp.kind === 'index_register' ? 3 : 2;
      span.textContent = `#${wp.id} · ${describeTarget(wp)} · ${formatHex(currentValue(wp), digits)}`;
      const removeBtn = document.createElement('button');
      removeBtn.type = 'button';
      removeBtn.textContent = 'Remove';
      removeBtn.addEventListener('click', () => {
        try {
          bridge.removeWatchpoint(wp.id);
          onEdit();
        } catch (err) {
          onError(err.message);
        }
      });
      li.appendChild(span);
      li.appendChild(removeBtn);
      list.appendChild(li);
    }
  }

  return { refresh };
}
