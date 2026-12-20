// js/panels/memory.js — the 4 KB RAM hex view: paged grid, address
// navigation, jump-to-PC/I, and paused-only byte editing (debugger-ui spec:
// edits apply only while paused; invalid values rejected and reverted).

import { clampInt, formatHex, parseHex } from '../util.js';
import { PAGE_SIZE, pageStart, buildRows } from './memory-grid.js';

const ROW_WIDTH = 16;
const RAM_MAX = 0xfff;

export function createMemoryPanel({ rootEl, bridge, onEdit, onError }) {
  let currentPage = 0x200; // the ROM load address

  const nav = document.createElement('div');
  nav.className = 'memory-nav';

  const prevBtn = document.createElement('button');
  prevBtn.type = 'button';
  prevBtn.textContent = 'Prev';
  const nextBtn = document.createElement('button');
  nextBtn.type = 'button';
  nextBtn.textContent = 'Next';
  const jumpInput = document.createElement('input');
  jumpInput.type = 'text';
  jumpInput.maxLength = 3;
  jumpInput.spellcheck = false;
  jumpInput.placeholder = 'addr';
  jumpInput.setAttribute('aria-label', 'Jump to address');
  const jumpBtn = document.createElement('button');
  jumpBtn.type = 'button';
  jumpBtn.textContent = 'Go';
  const pcBtn = document.createElement('button');
  pcBtn.type = 'button';
  pcBtn.textContent = 'PC';
  const iBtn = document.createElement('button');
  iBtn.type = 'button';
  iBtn.textContent = 'I';

  nav.appendChild(prevBtn);
  nav.appendChild(nextBtn);
  nav.appendChild(jumpInput);
  nav.appendChild(jumpBtn);
  nav.appendChild(pcBtn);
  nav.appendChild(iBtn);

  const grid = document.createElement('table');
  grid.className = 'memory-grid';

  rootEl.appendChild(nav);
  rootEl.appendChild(grid);

  prevBtn.addEventListener('click', () => gotoPage(currentPage - PAGE_SIZE));
  nextBtn.addEventListener('click', () => gotoPage(currentPage + PAGE_SIZE));
  jumpBtn.addEventListener('click', () => {
    const parsed = parseHex(jumpInput.value);
    if (!parsed.ok || parsed.value > RAM_MAX) {
      onError(`Invalid address: use 000–FFF`);
      return;
    }
    gotoPage(parsed.value);
  });
  pcBtn.addEventListener('click', () => gotoPage(bridge.pc));
  iBtn.addEventListener('click', () => gotoPage(bridge.i));

  function gotoPage(address) {
    currentPage = pageStart(clampInt(address, 0, RAM_MAX));
    renderGrid();
  }

  function commitCell(address, input) {
    const parsed = parseHex(input.value);
    if (!parsed.ok) {
      onError('Invalid byte: use 00–FF');
      input.value = formatHex(bridge.memoryRead(address), 2);
      return;
    }
    try {
      bridge.setMemory(address, parsed.value);
      onEdit();
    } catch (err) {
      onError(err.message);
      input.value = formatHex(bridge.memoryRead(address), 2);
    }
  }

  function renderGrid() {
    const paused = bridge.state === 'paused';
    const bytes = bridge.memoryRange(currentPage, PAGE_SIZE);
    const entries = buildRows(bytes, currentPage);
    const pc = bridge.pc;
    const iRegister = bridge.i;
    grid.replaceChildren();
    for (let rowStart = 0; rowStart < entries.length; rowStart += ROW_WIDTH) {
      const tr = document.createElement('tr');
      const addrTd = document.createElement('td');
      addrTd.className = 'addr';
      addrTd.textContent = formatHex(entries[rowStart].address, 3);
      tr.appendChild(addrTd);
      for (let col = 0; col < ROW_WIDTH && rowStart + col < entries.length; col += 1) {
        const entry = entries[rowStart + col];
        const td = document.createElement('td');
        if (entry.address === pc) td.classList.add('pc');
        if (entry.address === iRegister) td.classList.add('i');
        const input = document.createElement('input');
        input.type = 'text';
        input.maxLength = 2;
        input.spellcheck = false;
        input.value = formatHex(entry.value, 2);
        input.disabled = !paused;
        input.addEventListener('change', () => commitCell(entry.address, input));
        td.appendChild(input);
        tr.appendChild(td);
      }
      grid.appendChild(tr);
    }
  }

  function refresh() {
    // Never clobber an edit in progress.
    if (grid.contains(document.activeElement)) return;
    renderGrid();
  }

  return { refresh };
}
