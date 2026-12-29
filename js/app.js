// js/app.js — application bootstrap and wiring: Pyodide core load, tick loop,
// display, keyboard, controls, ROM loading, debugger panels, settings, and the
// halt banner. All decisions live in the tested modules; this file is DOM wiring.

import { loadCoreModule, MachineBridge } from './bridge.js';
import { computeLayout } from './display-geometry.js';
import { renderDisplay } from './display.js';
import { KeyTracker, hexKeyForCode, isTypingTarget } from './keyboard.js';
import { buttonStates, SpeedBinding } from './controls.js';
import { TickScheduler } from './tick.js';
import { RefreshGate } from './throttle.js';
import { SettingsStore } from './settings.js';
import { PanelRegistry } from './panels.js';
import { parseManifest, RomLoadFlow } from './roms.js';
import { Selection } from './panels/disasm-format.js';
import { createRegistersPanel } from './panels/registers.js';
import { createMemoryPanel } from './panels/memory.js';
import { createDisassemblyPanel } from './panels/disassembly.js';
import { createStackPanel } from './panels/stack.js';
import { createTimersKeysPanel } from './panels/timers-keys.js';
import { createBreakpointsPanel } from './panels/breakpoints.js';
import { createWatchpointsPanel } from './panels/watchpoints.js';

const MIN_TICK_RATE = 30;
const MAX_TICK_RATE = 240;

async function main() {
  const statusEl = document.getElementById('status');
  const statusReasonEl = document.getElementById('status-reason');
  const versionEl = document.getElementById('version');

  // Version display: package.json is the single source of truth for the
  // app version (pyproject.toml and CHANGELOG.md are guarded by
  // tests/test_version.py). Read it at runtime so the UI never hardcodes
  // a version that can drift; failure to load just leaves the label blank.
  fetch('package.json')
    .then((response) => (response.ok ? response.json() : null))
    .then((pkg) => {
      if (pkg?.version) versionEl.textContent = `v${pkg.version}`;
    })
    .catch(() => {});
  const promptEl = document.getElementById('prompt');
  const screenWrapEl = document.getElementById('screen-wrap');
  const canvas = document.getElementById('screen');
  const ctx = canvas.getContext('2d');
  const toastEl = document.getElementById('toast');

  let toastTimer = null;
  function toast(message) {
    toastEl.textContent = message;
    toastEl.hidden = false;
    if (toastTimer) clearTimeout(toastTimer);
    toastTimer = setTimeout(() => {
      toastEl.hidden = true;
    }, 4000);
  }

  // --- 1. Core load -------------------------------------------------------
  const readSourceFile = async (rel) => {
    const response = await fetch(rel);
    if (!response.ok) throw new Error(`failed to load ${rel}: HTTP ${response.status}`);
    return response.text();
  };
  let core;
  try {
    core = await loadCoreModule({ indexURL: 'vendor/pyodide/', readSourceFile });
  } catch (err) {
    statusEl.textContent = 'Failed to start emulator';
    toast(`Emulator failed to start: ${err.message}`);
    return;
  }
  const bridge = new MachineBridge(core.pyodide, core.machine);
  statusEl.textContent = 'Ready';

  // --- 2. Settings --------------------------------------------------------
  const settingsStore = new SettingsStore(window.localStorage);
  const settings = settingsStore.load();

  function persist(partial) {
    const result = settingsStore.save(partial);
    if (!result.ok) toast('Some settings were invalid and were reset to defaults');
    return result.settings;
  }

  let scalingMode = settings.scalingMode;
  let tickRate = settings.tickRateHz;
  let sizeFraction = settings.displaySizePct / 100;

  bridge.setSpeed(settings.speed);
  bridge.setSpriteWrapY(settings.spriteWrapY);

  // --- 3. Shared UI state -------------------------------------------------
  const selection = new Selection();
  const keyTracker = new KeyTracker();
  const refreshGate = new RefreshGate(100);
  const romFlow = new RomLoadFlow((name, bytes) => bridge.loadRom(bytes));

  // --- 4. Speed binding ---------------------------------------------------
  const speedSlider = document.getElementById('speed-slider');
  const speedNumber = document.getElementById('speed-number');
  const speedBinding = new SpeedBinding({
    apply: (speed) => {
      bridge.setSpeed(speed);
      persist({ speed });
    },
  });
  speedBinding.sync(settings.speed);
  speedSlider.value = String(settings.speed);
  speedNumber.value = String(settings.speed);

  speedSlider.addEventListener('input', () => {
    const result = speedBinding.setFromInput(speedSlider.value);
    if (result.ok) {
      speedNumber.value = String(result.speed);
    } else {
      speedSlider.value = String(speedBinding.speed);
    }
  });
  speedNumber.addEventListener('change', () => {
    const result = speedBinding.setFromInput(speedNumber.value);
    if (result.ok) {
      speedSlider.value = String(result.speed);
    } else {
      speedNumber.value = String(speedBinding.speed);
      toast('Speed must be 0.1–100 — the previous speed remains in effect');
    }
  });

  // --- 4b. Display size ---------------------------------------------------
  const sizeSlider = document.getElementById('size-slider');
  const sizeValue = document.getElementById('size-value');
  sizeSlider.value = String(settings.displaySizePct);
  sizeValue.textContent = `${settings.displaySizePct}%`;
  sizeSlider.addEventListener('input', () => {
    const pct = Number(sizeSlider.value);
    sizeFraction = pct / 100;
    sizeValue.textContent = `${pct}%`;
    persist({ displaySizePct: pct });
    renderFrame();
  });

  // --- 5. Main controls ---------------------------------------------------
  const runBtn = document.getElementById('run');
  const pauseBtn = document.getElementById('pause');
  const resetBtn = document.getElementById('reset');
  const stepBtn = document.getElementById('step');

  runBtn.addEventListener('click', () => {
    bridge.resume();
    afterStateChange();
  });
  pauseBtn.addEventListener('click', () => {
    bridge.pause();
    afterStateChange();
  });
  resetBtn.addEventListener('click', () => {
    bridge.reset();
    selection.clear();
    afterStateChange();
  });

  function updateControls() {
    const states = buttonStates({ hasRom: bridge.hasRom, state: bridge.state });
    runBtn.disabled = !states.run;
    pauseBtn.disabled = !states.pause;
    resetBtn.disabled = !states.reset;
    // Step lives in the debugger header but is enabled by the same rules;
    // gating it here keeps it correct even when the Disassembly panel (which
    // also sets it) is closed and refreshAll does not refresh it.
    stepBtn.disabled = !states.step;
  }

  // --- 6. Debugger panels -------------------------------------------------
  const PANELS = [
    { id: 'registers', title: 'Registers', create: createRegistersPanel },
    { id: 'memory', title: 'Memory', create: createMemoryPanel },
    {
      id: 'disassembly',
      title: 'Disassembly',
      create: (args) => createDisassemblyPanel({ ...args, selection, stepButton: stepBtn }),
    },
    { id: 'stack', title: 'Stack', create: createStackPanel },
    { id: 'timers-keys', title: 'Timers & Keys', create: createTimersKeysPanel },
    { id: 'breakpoints', title: 'Breakpoints', create: createBreakpointsPanel },
    { id: 'watchpoints', title: 'Watchpoints', create: createWatchpointsPanel },
  ];

  const onError = (message) => toast(message);
  const onEdit = () => afterStateChange();

  const registry = new PanelRegistry({
    container: document.getElementById('panels'),
    deps: { bridge, onEdit, onError },
    onChange: (openIds) => persist({ panelsOpen: openIds }),
  });
  for (const panel of PANELS) {
    registry.register({ id: panel.id, title: panel.title, create: panel.create });
  }
  registry.restore(settings.panelsOpen);

  const togglesEl = document.getElementById('panel-toggles');
  function buildToggles() {
    togglesEl.replaceChildren();
    for (const panel of PANELS) {
      const label = document.createElement('label');
      const checkbox = document.createElement('input');
      checkbox.type = 'checkbox';
      checkbox.checked = registry.isOpen(panel.id);
      checkbox.addEventListener('change', () => registry.toggle(panel.id));
      label.appendChild(checkbox);
      label.appendChild(document.createTextNode(panel.title));
      togglesEl.appendChild(label);
    }
  }

  function refreshPanels() {
    registry.refreshAll();
  }

  // --- 7. Halt banner -----------------------------------------------------
  function updateStatusReason() {
    if (!bridge.hasRom) {
      statusReasonEl.textContent = 'NO ROM';
      return;
    }
    const reason = bridge.blockedReason;
    if (bridge.state === 'running') {
      statusReasonEl.textContent =
        reason === 'waiting_for_key' ? 'RUNNING — waiting for key (Fx0A)' : 'RUNNING';
      return;
    }
    if (reason === 'breakpoint') {
      const pc = bridge.pc.toString(16).toUpperCase().padStart(3, '0');
      statusReasonEl.textContent = `PAUSED — BREAKPOINT at 0x${pc}`;
    } else if (reason === 'watchpoint') {
      const ids = bridge.triggeredWatchpoints.map((id) => `#${id}`).join(', ');
      statusReasonEl.textContent = `PAUSED — WATCHPOINT ${ids}`;
    } else if (reason === 'waiting_for_key') {
      statusReasonEl.textContent = 'PAUSED — waiting for key (Fx0A)';
    } else {
      statusReasonEl.textContent = 'PAUSED';
    }
  }

  function afterStateChange() {
    refreshGate.force();
    updateControls();
    updateStatusReason();
    refreshPanels();
  }

  // --- 8. Display ---------------------------------------------------------
  function renderFrame() {
    const rect = screenWrapEl.getBoundingClientRect();
    const boxWidth = Math.max(64, rect.width - 32);
    const boxHeight = Math.max(32, rect.height - 32);
    const layout = computeLayout(boxWidth, boxHeight, scalingMode, sizeFraction);
    canvas.width = layout.width;
    canvas.height = layout.height;
    canvas.classList.toggle('smooth', scalingMode === 'smooth');
    renderDisplay(ctx, bridge.display(), layout, scalingMode);
  }

  window.addEventListener('resize', renderFrame);

  // --- 9. Tick loop -------------------------------------------------------
  const scheduler = new TickScheduler({
    onTick: (realDt) => {
      const prevState = bridge.state;
      bridge.advance(realDt);
      renderFrame();
      if (bridge.state !== prevState) {
        // Halt (breakpoint/watchpoint) or resume: refresh immediately.
        afterStateChange();
        return;
      }
      if (bridge.state === 'running') {
        const now = performance.now();
        if (refreshGate.shouldRefresh(now, true)) {
          refreshPanels();
          updateStatusReason();
        }
      }
    },
  });
  scheduler.setTickRate(tickRate);
  scheduler.start();

  // --- 10. ROM loading ----------------------------------------------------
  const romListEl = document.getElementById('rom-list');
  const openRomBtn = document.getElementById('open-rom');
  const romFileEl = document.getElementById('rom-file');
  let manifestEntries = [];

  try {
    const response = await fetch('roms/roms.json');
    if (response.ok) {
      const parsed = parseManifest(await response.text());
      if (parsed.ok) manifestEntries = parsed.entries;
    }
  } catch {
    // No manifest: Open ROM remains available.
  }
  for (const entry of manifestEntries) {
    const option = document.createElement('option');
    option.value = entry.file;
    option.textContent = entry.name;
    romListEl.appendChild(option);
  }

  function describeRomError(result) {
    if (result.error === 'empty') return 'The ROM is empty.';
    if (result.error === 'oversized') return `The ROM is too large (maximum 3584 bytes).`;
    return `Could not load the ROM: ${result.message}`;
  }

  function loadRomBytes(name, bytes, sourceFile) {
    const result = romFlow.load(name, bytes);
    if (!result.ok) {
      toast(describeRomError(result));
      return;
    }
    promptEl.hidden = true;
    selection.clear();
    if (sourceFile) romListEl.value = sourceFile;
    afterStateChange();
  }

  romListEl.addEventListener('change', async () => {
    const file = romListEl.value;
    const entry = manifestEntries.find((item) => item.file === file);
    if (!entry) return;
    try {
      const response = await fetch(`roms/${encodeURIComponent(file)}`);
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      const bytes = new Uint8Array(await response.arrayBuffer());
      loadRomBytes(entry.name, bytes, file);
    } catch (err) {
      toast(`Could not read the ROM file: ${err.message}`);
    }
  });

  openRomBtn.addEventListener('click', () => romFileEl.click());
  romFileEl.addEventListener('change', async () => {
    const file = romFileEl.files[0];
    if (!file) return;
    try {
      const bytes = new Uint8Array(await file.arrayBuffer());
      loadRomBytes(file.name, bytes);
    } catch (err) {
      toast(`Could not read the file: ${err.message}`);
    }
    romFileEl.value = '';
  });

  // --- 11. Keyboard -------------------------------------------------------
  window.addEventListener('keydown', (event) => {
    if (isTypingTarget(event.target)) return;
    const result = keyTracker.press(event.code, { repeat: event.repeat });
    if (result.handled) {
      bridge.pressKey(hexKeyForCode(event.code));
      event.preventDefault();
    }
  });
  window.addEventListener('keyup', (event) => {
    if (isTypingTarget(event.target)) return;
    const result = keyTracker.release(event.code);
    if (result.handled) {
      bridge.releaseKey(hexKeyForCode(event.code));
    }
  });

  function releaseAllKeys() {
    const codes = keyTracker.pressedCodes();
    keyTracker.releaseAll();
    for (const code of codes) {
      const hexKey = hexKeyForCode(code);
      if (hexKey !== null) bridge.releaseKey(hexKey);
    }
  }

  window.addEventListener('blur', releaseAllKeys);
  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState === 'hidden') releaseAllKeys();
  });
  // Focus moving into a debugger control releases held keys (no stuck input).
  document.addEventListener('focusin', (event) => {
    if (isTypingTarget(event.target)) releaseAllKeys();
  });

  // --- 12. Settings dialog ------------------------------------------------
  const settingsDialog = document.getElementById('settings-dialog');
  const settingsForm = document.getElementById('settings-form');
  const settingSpeed = document.getElementById('setting-speed');
  const settingTick = document.getElementById('setting-tick');
  const settingWrap = document.getElementById('setting-wrap');

  document.getElementById('settings-btn').addEventListener('click', () => {
    settingSpeed.value = String(speedBinding.speed);
    settingTick.value = String(tickRate);
    settingWrap.checked = bridge.spriteWrapY;
    for (const radio of settingsForm.querySelectorAll('input[name="scaling"]')) {
      radio.checked = radio.value === scalingMode;
    }
    settingsDialog.showModal();
  });

  settingsForm.addEventListener('submit', (event) => {
    const action = event.submitter ? event.submitter.value : 'cancel';
    if (action !== 'apply') return; // Cancel preserves values (spec).

    const speedResult = speedBinding.setFromInput(settingSpeed.value);
    if (speedResult.ok) {
      speedSlider.value = String(speedResult.speed);
      speedNumber.value = String(speedResult.speed);
    } else {
      toast('Speed must be 0.1–100 — the previous speed remains in effect');
    }

    const tickParsed = Number(settingTick.value);
    if (Number.isInteger(tickParsed) && tickParsed >= MIN_TICK_RATE && tickParsed <= MAX_TICK_RATE) {
      tickRate = tickParsed;
      scheduler.setTickRate(tickRate);
    } else {
      toast('Tick rate must be 30–240 Hz — the previous rate remains in effect');
    }

    if (settingWrap.checked !== bridge.spriteWrapY) {
      bridge.setSpriteWrapY(settingWrap.checked);
    }

    const scalingRadio = settingsForm.querySelector('input[name="scaling"]:checked');
    if (scalingRadio && scalingRadio.value !== scalingMode) {
      scalingMode = scalingRadio.value;
      renderFrame();
    }

    persist({
      speed: speedBinding.speed,
      tickRateHz: tickRate,
      spriteWrapY: bridge.spriteWrapY,
      scalingMode,
    });
    afterStateChange();
  });

  // --- 13. Debug/test hook (used by the e2e suite) ------------------------
  window.__qwenchip8Web = { bridge, registry, settings: () => settingsStore.load() };

  // --- 14. Initial paint --------------------------------------------------
  buildToggles();
  renderFrame();
  updateControls();
  updateStatusReason();
  refreshPanels();
}

main().catch((err) => {
  const statusEl = document.getElementById('status');
  if (statusEl) statusEl.textContent = 'Failed to start emulator';
  console.error(err);
});
