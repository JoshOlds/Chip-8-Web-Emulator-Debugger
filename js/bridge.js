// js/bridge.js — loads the Python emulation core into Pyodide and wraps the
// Machine in a plain-JS API. The core files under chip8/ are served verbatim
// (read by `readSourceFile`: HTTP fetch in the browser, fs in Node) and written
// into Pyodide's MEMFS as a real package, so the core's relative imports work
// unchanged. Python exceptions are translated to JS Errors with a `kind`
// property: 'rom' | 'debug' | 'value' | 'runtime'.
//
// The Pyodide loader is resolved at runtime: the npm `pyodide` package in Node
// (dev/test), or the global `loadPyodide` set by vendor/pyodide/pyodide.js in
// the browser.

const CORE_FILES = [
  'chip8/__init__.py',
  'chip8/core/__init__.py',
  'chip8/core/machine.py',
  'chip8/core/debug.py',
  'chip8/core/disasm.py',
  'chip8/core/opcode_table.py',
  'chip8/core/rom.py',
  'chip8/core/settings.py',
];

const MEMFS_BASE = '/home/pyodide/qwenchip8';

const KIND_BY_PYTHON_TYPE = {
  RomError: 'rom',
  DebugError: 'debug',
  ValueError: 'value',
};

async function resolveLoadPyodide() {
  try {
    const mod = await import('pyodide');
    return mod.loadPyodide;
  } catch {
    if (typeof globalThis.loadPyodide === 'function') {
      return globalThis.loadPyodide;
    }
    throw new Error(
      'Pyodide loader unavailable: use the npm "pyodide" package (Node) or include vendor/pyodide/pyodide.js (browser)'
    );
  }
}

// Pyodide surfaces Python exceptions as `PythonError` (an Error subclass) with
// `.type` = the Python exception class name and `.message` = the full traceback.
function translate(err) {
  if (!(err instanceof Error) || err.type === undefined) {
    return err;
  }
  const out = new Error(cleanTracebackMessage(err.message));
  out.kind = KIND_BY_PYTHON_TYPE[err.type] ?? 'runtime';
  out.pythonType = err.type;
  return out;
}

// The last non-empty traceback line is "module.Class: message" (or just the
// message for builtins); keep the message, drop the location noise.
function cleanTracebackMessage(traceback) {
  const lines = String(traceback)
    .split('\n')
    .filter((line) => line.trim().length > 0);
  const last = lines[lines.length - 1] ?? String(traceback);
  const match = last.match(/^[^:]+:\s*(.*)$/);
  return match ? match[1] : last;
}

// Rows arrive from the Python helpers as plain nested arrays (via toJs), so
// there are no PyProxy lifetime concerns here — index access only.
function decodedRowToPlain(r) {
  return {
    address: r[0],
    opcode: r[1],
    mnemonic: r[2],
    operands: r[3],
    text: r[4],
    summary: r[5],
    registersRead: r[6],
    registersWritten: r[7],
    flagNote: r[8],
    effects: r[9],
    isDefined: r[10],
  };
}

export async function loadCoreModule({ indexURL, readSourceFile }) {
  const loadPyodide = await resolveLoadPyodide();
  // indexURL points at the vendored browser runtime (vendor/pyodide/). In Node
  // (npm package) omit it: the package loads its own runtime files, which are
  // ESM-clean there — the vendored UMD asm.js is not importable as an ES module.
  const pyodide = indexURL ? await loadPyodide({ indexURL }) : await loadPyodide();
  for (const rel of CORE_FILES) {
    const text = await readSourceFile(rel);
    const dest = `${MEMFS_BASE}/${rel}`;
    const dirs = dest.split('/').slice(1, -1);
    let cur = '';
    for (const part of dirs) {
      cur += `/${part}`;
      try {
        pyodide.FS.mkdir(cur);
      } catch {
        // Directory already exists — fine.
      }
    }
    pyodide.FS.writeFile(dest, text);
  }
  await pyodide.runPythonAsync(`
import sys
sys.path.insert(0, '${MEMFS_BASE}')
from chip8.core.machine import Machine
from chip8.core.debug import WatchTarget as _WatchTarget
from chip8.core.disasm import disassemble_window, decode_opcode

_machine = Machine()

# Helpers return flattened tuples of primitives so the JS side can convert
# them with toJs() and never hold a borrowed PyProxy past its iterator.
def _disasm_window(center):
    return tuple(
        (e.address, e.opcode, e.mnemonic, e.operands, e.text, e.summary,
         tuple(e.registers_read), tuple(e.registers_written), e.flag_note,
         tuple(e.effects), e.is_defined)
        for e in disassemble_window(_machine.memory_range(0, 4096), center)
    )

def _lookup(opcode):
    e = decode_opcode(opcode)
    return (e.address, e.opcode, e.mnemonic, e.operands, e.text, e.summary,
            tuple(e.registers_read), tuple(e.registers_written), e.flag_note,
            tuple(e.effects), e.is_defined)

def _watchpoint_list():
    return tuple((wid, t.kind.value, t.index) for wid, t in _machine.watchpoints.items())
`);
  return { pyodide, machine: pyodide.globals.get('_machine') };
}

export class MachineBridge {
  constructor(pyodide, machine) {
    this._pyodide = pyodide;
    this._m = machine;
    this._hasRom = false;
  }

  guard(fn) {
    try {
      return fn();
    } catch (err) {
      throw translate(err);
    }
  }

  // --- lifecycle ---
  loadRom(bytes) {
    this.guard(() => this._m.load_rom(bytes));
    this._hasRom = true;
  }

  /** True once a ROM has been loaded into this bridge's machine. */
  get hasRom() {
    return this._hasRom;
  }

  reset() {
    this.guard(() => this._m.reset());
  }

  // --- execution ---
  setSpeed(multiplier) {
    this.guard(() => this._m.set_speed(multiplier));
  }

  get speed() {
    return this.guard(() => this._m.speed);
  }

  setRngSeed(seed) {
    this.guard(() => this._m.set_rng_seed(seed));
  }

  advance(realDt) {
    return this.guard(() => this._m.advance(realDt));
  }

  stepOne() {
    this.guard(() => this._m.step_one());
  }

  pause() {
    this.guard(() => this._m.pause());
  }

  resume() {
    this.guard(() => this._m.resume());
  }

  get state() {
    return this.guard(() => this._m.state.value);
  }

  get blockedReason() {
    return this.guard(() => this._m.blocked_reason.value);
  }

  pressKey(key) {
    this.guard(() => this._m.press_key(key));
  }

  releaseKey(key) {
    this.guard(() => this._m.release_key(key));
  }

  get spriteWrapY() {
    return this.guard(() => this._m.sprite_wrap_y);
  }

  setSpriteWrapY(enabled) {
    this.guard(() => this._m.set_sprite_wrap_y(enabled));
  }

  // --- state accessors ---
  get vRegisters() {
    return this.guard(() => this._m.v_registers.toJs());
  }

  get i() {
    return this.guard(() => this._m.i);
  }

  get pc() {
    return this.guard(() => this._m.pc);
  }

  get stack() {
    return this.guard(() => this._m.stack.toJs());
  }

  get sp() {
    return this.guard(() => this._m.sp);
  }

  get delayTimer() {
    return this.guard(() => this._m.delay_timer);
  }

  get soundTimer() {
    return this.guard(() => this._m.sound_timer);
  }

  get keys() {
    return this.guard(() => this._m.keys.toJs());
  }

  display() {
    return this.guard(() => Uint8Array.from(this._m.display));
  }

  memoryRead(address) {
    return this.guard(() => this._m.memory_read(address));
  }

  memoryRange(start, length) {
    return this.guard(() => Uint8Array.from(this._m.memory_range(start, length)));
  }

  // --- debug configuration ---
  addBreakpoint(address) {
    this.guard(() => this._m.add_breakpoint(address));
  }

  removeBreakpoint(address) {
    this.guard(() => this._m.remove_breakpoint(address));
  }

  get breakpoints() {
    // frozenset of ints: Array.from materializes primitives during iteration
    // (toJs does not convert sets).
    return this.guard(() => Array.from(this._m.breakpoints));
  }

  addWatchpoint({ kind, index }) {
    return this.guard(() => {
      const watchTarget = this._pyodide.globals.get('_WatchTarget');
      let target;
      if (kind === 'v_register') {
        target = watchTarget.register(index);
      } else if (kind === 'index_register') {
        target = watchTarget.index_register();
      } else if (kind === 'memory') {
        target = watchTarget.memory(index);
      } else {
        throw new Error(`unknown watch target kind: ${kind}`);
      }
      return this._m.add_watchpoint(target);
    });
  }

  removeWatchpoint(watchId) {
    this.guard(() => this._m.remove_watchpoint(watchId));
  }

  get watchpoints() {
    return this.guard(() =>
      this._pyodide
        .globals.get('_watchpoint_list')()
        .toJs()
        .map(([id, kind, index]) => ({ id, kind, index }))
    );
  }

  get triggeredWatchpoints() {
    return this.guard(() => this._m.triggered_watchpoints.toJs());
  }

  // --- guarded edits (raise kind 'debug' while running, 'value' out of range) ---
  setRegister(index, value) {
    this.guard(() => this._m.set_register(index, value));
  }

  setIndex(value) {
    this.guard(() => this._m.set_index(value));
  }

  setPc(address) {
    this.guard(() => this._m.set_pc(address));
  }

  setDelayTimer(value) {
    this.guard(() => this._m.set_delay_timer(value));
  }

  setSoundTimer(value) {
    this.guard(() => this._m.set_sound_timer(value));
  }

  setMemory(address, value) {
    this.guard(() => this._m.set_memory(address, value));
  }

  // --- disassembly and opcode metadata (single source of truth: the core table) ---
  disassembleWindow(pc) {
    return this.guard(() =>
      this._pyodide.globals.get('_disasm_window')(pc).toJs().map(decodedRowToPlain)
    );
  }

  lookupOpcode(opcode) {
    return this.guard(() => decodedRowToPlain(this._pyodide.globals.get('_lookup')(opcode).toJs()));
  }
}
