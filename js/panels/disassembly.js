// js/panels/disassembly.js — live disassembly window around the PC: PC row
// highlighted, breakpoint marks, hover/click drives the Level-2 explanation
// pane (single source of truth: the core opcode table), and hosts the
// debugger's Step-Into control (debug-only, paused + ROM only).

import { formatRow } from './disasm-format.js';

export function createDisassemblyPanel({ rootEl, bridge, onEdit, onError, selection, stepButton }) {
  const table = document.createElement('table');
  table.className = 'disasm-table';
  const explanation = document.createElement('div');
  explanation.className = 'explanation';
  rootEl.appendChild(table);
  rootEl.appendChild(explanation);

  let entries = [];

  // Step-Into: exactly one instruction, only while paused with a ROM
  // (debug-control spec); timers do not tick during a step (core behavior).
  if (stepButton) {
    stepButton.addEventListener('click', () => {
      try {
        bridge.stepOne();
        onEdit();
      } catch (err) {
        onError(err.message);
      }
    });
  }

  function renderExplanation(entry) {
    const info = bridge.lookupOpcode(entry.opcode);
    explanation.replaceChildren();
    const heading = document.createElement('h4');
    heading.textContent = entry.text;
    const summary = document.createElement('p');
    summary.textContent = info.summary;
    const meta = document.createElement('p');
    meta.className = 'meta';
    const reads = info.registersRead.length > 0 ? info.registersRead.join(', ') : '—';
    const writes = info.registersWritten.length > 0 ? info.registersWritten.join(', ') : '—';
    const effects = info.effects.length > 0 ? ` · ${info.effects.join(', ')}` : '';
    meta.textContent = `reads: ${reads} · writes: ${writes} · VF: ${info.flagNote}${effects}`;
    explanation.appendChild(heading);
    explanation.appendChild(summary);
    explanation.appendChild(meta);
  }

  function renderPlaceholder() {
    explanation.replaceChildren();
    const heading = document.createElement('h4');
    heading.textContent = 'Opcode explanation';
    const hint = document.createElement('p');
    hint.textContent = 'Select or hover an instruction.';
    explanation.appendChild(heading);
    explanation.appendChild(hint);
  }

  function findEntry(address) {
    return entries.find((entry) => entry.address === address) ?? null;
  }

  function renderRows() {
    const pc = bridge.pc;
    const breakpoints = bridge.breakpoints;
    entries = bridge.disassembleWindow(pc);
    table.replaceChildren();
    let pcEntry = null;
    for (const entry of entries) {
      const row = formatRow(entry, { pc, breakpoints });
      if (row.isPc) pcEntry = entry;
      const tr = document.createElement('tr');
      if (row.isPc) tr.classList.add('pc');
      if (!row.isDefined) tr.classList.add('undef');
      const addrTd = document.createElement('td');
      addrTd.className = 'addr';
      addrTd.textContent = row.hasBreakpoint ? `● ${row.addressText}` : row.addressText;
      const textTd = document.createElement('td');
      textTd.textContent = row.text;
      tr.appendChild(addrTd);
      tr.appendChild(textTd);
      tr.addEventListener('click', () => {
        selection.select(entry.address);
        renderExplanation(entry);
      });
      tr.addEventListener('mouseenter', () => renderExplanation(entry));
      tr.addEventListener('mouseleave', () => {
        const selected = selection.selected;
        const target = selected !== null ? findEntry(selected) : pcEntry;
        if (target) renderExplanation(target);
        else renderPlaceholder();
      });
      table.appendChild(tr);
    }
    // Default explanation: the sticky selection, else the PC instruction.
    const selected = selection.selected;
    const target = selected !== null ? findEntry(selected) : pcEntry;
    if (target) renderExplanation(target);
    else renderPlaceholder();
  }

  function refresh() {
    renderRows();
    if (stepButton) {
      stepButton.disabled = !(bridge.hasRom && bridge.state === 'paused');
    }
  }

  return { refresh };
}
