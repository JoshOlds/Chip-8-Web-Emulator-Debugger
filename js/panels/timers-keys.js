// js/panels/timers-keys.js — delay & sound timers (paused-only editing) and
// the live 16-key state grid (debugger-ui spec).

import { formatHex, parseByte } from '../util.js';

const KEYPAD_LAYOUT = [
  [0x1, 0x2, 0x3, 0xc],
  [0x4, 0x5, 0x6, 0xd],
  [0x7, 0x8, 0x9, 0xe],
  [0xa, 0x0, 0xb, 0xf],
];

export function createTimersKeysPanel({ rootEl, bridge, onEdit, onError }) {
  const timerTable = document.createElement('table');
  timerTable.className = 'timers';
  const delayInput = addTimerRow(timerTable, 'Delay', 'delay');
  const soundInput = addTimerRow(timerTable, 'Sound', 'sound');
  rootEl.appendChild(timerTable);

  function addTimerRow(table, labelText, which) {
    const row = document.createElement('tr');
    const th = document.createElement('th');
    th.textContent = labelText;
    const td = document.createElement('td');
    const input = document.createElement('input');
    input.type = 'text';
    input.maxLength = 2;
    input.spellcheck = false;
    input.addEventListener('change', () => commitTimer(which, input));
    td.appendChild(input);
    row.appendChild(th);
    row.appendChild(td);
    table.appendChild(row);
    return input;
  }

  function timerValue(which) {
    return which === 'delay' ? bridge.delayTimer : bridge.soundTimer;
  }

  function commitTimer(which, input) {
    const parsed = parseByte(input.value);
    if (!parsed.ok) {
      onError(`Invalid ${which} timer: use 00–FF`);
      input.value = formatHex(timerValue(which), 2);
      return;
    }
    try {
      if (which === 'delay') {
        bridge.setDelayTimer(parsed.value);
      } else {
        bridge.setSoundTimer(parsed.value);
      }
      onEdit();
    } catch (err) {
      onError(err.message);
      input.value = formatHex(timerValue(which), 2);
    }
  }

  const grid = document.createElement('div');
  grid.className = 'keypad';
  const keyCells = new Map();
  for (const rowKeys of KEYPAD_LAYOUT) {
    const row = document.createElement('div');
    row.className = 'keypad-row';
    for (const key of rowKeys) {
      const cell = document.createElement('div');
      cell.className = 'key-cell';
      cell.textContent = formatHex(key, 1);
      row.appendChild(cell);
      keyCells.set(key, cell);
    }
    grid.appendChild(row);
  }
  rootEl.appendChild(grid);

  function refresh() {
    const paused = bridge.state === 'paused';
    delayInput.disabled = !paused;
    if (document.activeElement !== delayInput) {
      delayInput.value = formatHex(bridge.delayTimer, 2);
    }
    soundInput.disabled = !paused;
    if (document.activeElement !== soundInput) {
      soundInput.value = formatHex(bridge.soundTimer, 2);
    }
    const keys = bridge.keys;
    keyCells.forEach((cell, key) => {
      cell.classList.toggle('down', keys[key] === true);
    });
  }

  return { refresh };
}
