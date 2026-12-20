// js/panels/breakpoints.js — breakpoint management UI: add valid addresses
// (0x000–0xFFF), remove existing ones; invalid addresses are reported and
// leave the machine's breakpoints unchanged (debugger-ui spec).

import { formatHex, parseHex } from '../util.js';

const RAM_MAX = 0xfff;

export function createBreakpointsPanel({ rootEl, bridge, onEdit, onError }) {
  const addForm = document.createElement('div');
  addForm.className = 'bp-add';
  const input = document.createElement('input');
  input.type = 'text';
  input.maxLength = 3;
  input.spellcheck = false;
  input.placeholder = 'addr';
  input.setAttribute('aria-label', 'Breakpoint address');
  const addBtn = document.createElement('button');
  addBtn.type = 'button';
  addBtn.textContent = 'Add';
  addForm.appendChild(input);
  addForm.appendChild(addBtn);

  const list = document.createElement('ul');
  list.className = 'bp-list';
  rootEl.appendChild(addForm);
  rootEl.appendChild(list);

  function addFromInput() {
    const parsed = parseHex(input.value);
    if (!parsed.ok || parsed.value > RAM_MAX) {
      onError('Invalid breakpoint address: use 000–FFF');
      return;
    }
    try {
      bridge.addBreakpoint(parsed.value);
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

  function refresh() {
    list.replaceChildren();
    const sorted = [...bridge.breakpoints].sort((a, b) => a - b);
    for (const address of sorted) {
      const li = document.createElement('li');
      const span = document.createElement('span');
      span.textContent = formatHex(address, 3);
      const removeBtn = document.createElement('button');
      removeBtn.type = 'button';
      removeBtn.textContent = 'Remove';
      removeBtn.addEventListener('click', () => {
        try {
          bridge.removeBreakpoint(address);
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
