// js/panels/registers.js — V0–VF, I, PC: live view with paused-only editing
// (debugger-ui spec: edits apply only while paused; invalid values are
// rejected gracefully and the cell reverts to the machine's value).

import { formatHex, parseHex } from '../util.js';

const V_COUNT = 16;
const BYTE_MAX = 0xff;
const WORD_MAX = 0xfff;

export function createRegistersPanel({ rootEl, bridge, onEdit, onError }) {
  const table = document.createElement('table');
  table.className = 'registers';

  const vInputs = [];
  for (let i = 0; i < V_COUNT; i += 1) {
    vInputs.push(addInputRow(table, `V${i.toString(16).toUpperCase()}`, 2, (input) =>
      commitWord(input, bridge.vRegisters[i], BYTE_MAX, (value) => bridge.setRegister(i, value), 2),
    ));
  }
  const iInput = addInputRow(table, 'I', 3, (input) =>
    commitWord(input, bridge.i, WORD_MAX, (value) => bridge.setIndex(value), 3),
  );
  const pcInput = addInputRow(table, 'PC', 3, (input) =>
    commitWord(input, bridge.pc, WORD_MAX, (value) => bridge.setPc(value), 3),
  );
  rootEl.appendChild(table);

  function addInputRow(table, labelText, digits, onChange) {
    const row = document.createElement('tr');
    const th = document.createElement('th');
    th.textContent = labelText;
    const td = document.createElement('td');
    const input = document.createElement('input');
    input.type = 'text';
    input.maxLength = digits;
    input.spellcheck = false;
    input.addEventListener('change', () => onChange(input));
    td.appendChild(input);
    row.appendChild(th);
    row.appendChild(td);
    table.appendChild(row);
    return input;
  }

  function commitWord(input, currentValue, max, apply, digits) {
    const parsed = parseHex(input.value);
    if (!parsed.ok || parsed.value > max) {
      onError(`Invalid value: use 0–${formatHex(max, digits)}`);
      input.value = formatHex(currentValue, digits);
      return;
    }
    try {
      apply(parsed.value);
      onEdit();
    } catch (err) {
      onError(err.message);
      input.value = formatHex(currentValue, digits);
    }
  }

  function refresh() {
    const paused = bridge.state === 'paused';
    const v = bridge.vRegisters;
    vInputs.forEach((input, i) => {
      input.disabled = !paused;
      if (document.activeElement !== input) {
        input.value = formatHex(v[i], 2);
      }
    });
    iInput.disabled = !paused;
    if (document.activeElement !== iInput) {
      iInput.value = formatHex(bridge.i, 3);
    }
    pcInput.disabled = !paused;
    if (document.activeElement !== pcInput) {
      pcInput.value = formatHex(bridge.pc, 3);
    }
  }

  return { refresh };
}
