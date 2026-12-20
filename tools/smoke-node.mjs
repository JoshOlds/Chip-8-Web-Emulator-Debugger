// tools/smoke-node.mjs — Node+Pyodide integration smoke test for the core bridge.
// Run from the repo root: node tools/smoke-node.mjs   (or: npm run smoke)
import { readFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { loadCoreModule, MachineBridge } from '../js/bridge.js';

const repoRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const readSourceFile = (rel) => readFileSync(path.join(repoRoot, rel), 'utf8');

let failures = 0;
function check(name, fn) {
  try {
    fn();
    console.log(`ok ${name}`);
  } catch (err) {
    failures += 1;
    console.log(`FAIL ${name}: ${err.message}`);
  }
}
function assert(cond, msg) {
  if (!cond) throw new Error(msg);
}

let bridge;
try {
  // No indexURL: Node uses the npm pyodide package's own runtime (same 0.28.2
  // wasm as vendor/pyodide/, which the browser e2e exercises).
  const { pyodide, machine } = await loadCoreModule({ readSourceFile });
  bridge = new MachineBridge(pyodide, machine);
} catch (err) {
  console.error(`FAIL 1 machine construction: ${err.message}`);
  process.exit(1);
}
console.log('ok 1 machine constructed under Pyodide');

const ibmBytes = new Uint8Array(readFileSync(path.join(repoRoot, 'roms/2-ibm-logo.ch8')));

check('2 empty ROM rejected as rom error', () => {
  let err = null;
  try {
    bridge.loadRom(new Uint8Array([]));
  } catch (e) {
    err = e;
  }
  assert(err !== null, 'no error thrown');
  assert(err.kind === 'rom', `kind is ${err.kind}, expected rom`);
});

check('3 oversized ROM rejected as rom error', () => {
  let err = null;
  try {
    bridge.loadRom(new Uint8Array(4000).fill(0));
  } catch (e) {
    err = e;
  }
  assert(err !== null, 'no error thrown');
  assert(err.kind === 'rom', `kind is ${err.kind}, expected rom`);
});

check('4 IBM logo loads, machine paused', () => {
  bridge.loadRom(ibmBytes);
  assert(bridge.state === 'paused', `state is ${bridge.state}`);
  assert(bridge.hasRom === true, 'hasRom not set after loadRom');
});

check('5 paused advance executes nothing; running advance executes', () => {
  assert(bridge.advance(0.05) === 0, 'paused advance executed instructions');
  bridge.resume();
  const n = bridge.advance(0.05);
  assert(n > 0, `running advance executed ${n}`);
  // Run ~1 virtual second so the logo is actually drawn (35 instructions is not enough).
  for (let i = 0; i < 10; i += 1) bridge.advance(0.1);
});

check('6 display snapshot is 2048 bytes with lit pixels', () => {
  const display = bridge.display();
  assert(display.length === 2048, `length ${display.length}`);
  assert(display.some((p) => p === 1), 'no lit pixels after running IBM logo');
});

check('7 step works paused, rejected running', () => {
  bridge.pause();
  bridge.stepOne();
  bridge.resume();
  let err = null;
  try {
    bridge.stepOne();
  } catch (e) {
    err = e;
  }
  assert(err !== null && err.kind === 'debug', `expected debug error, got ${err?.kind}`);
  bridge.pause();
});

check('8 register edit works paused, rejected running', () => {
  bridge.setRegister(0, 0);
  bridge.resume();
  let err = null;
  try {
    bridge.setRegister(0, 0);
  } catch (e) {
    err = e;
  }
  assert(err !== null && err.kind === 'debug', `expected debug error, got ${err?.kind}`);
  bridge.pause();
});

check('9 disassembly window includes PC', () => {
  const entries = bridge.disassembleWindow(0x200);
  assert(entries.length >= 10, `only ${entries.length} entries`);
  assert(entries.some((e) => e.address === 0x200), 'window does not include 0x200');
  assert(entries.every((e) => typeof e.text === 'string' && e.text.length > 0), 'empty text');
});

check('10 opcode lookup', () => {
  assert(bridge.lookupOpcode(0x8124).mnemonic === 'ADD', '0x8124 not ADD');
  assert(bridge.lookupOpcode(0x6A3F).mnemonic === 'LD', '0x6A3F not LD');
});

check('11 speed validation', () => {
  let err = null;
  try {
    bridge.setSpeed(0.05);
  } catch (e) {
    err = e;
  }
  assert(err !== null && err.kind === 'value', `expected value error, got ${err?.kind}`);
  bridge.setSpeed(2);
  assert(bridge.speed === 2, `speed is ${bridge.speed}`);
});

check('12 breakpoint halts before fetch', () => {
  // The core exempts the breakpoint at the resume PC (design decision 5:
  // "resume continues past the breakpoint"), so the halt is observed at the
  // NEXT instruction: breakpoint at 0x202, resume PC 0x200.
  bridge.setPc(0x200);
  bridge.addBreakpoint(0x202);
  assert(bridge.breakpoints.includes(0x202), 'breakpoint not registered');
  bridge.resume();
  bridge.advance(0.05);
  assert(bridge.state === 'paused', `state is ${bridge.state}`);
  assert(bridge.blockedReason === 'breakpoint', `reason is ${bridge.blockedReason}`);
  assert(bridge.pc === 0x202, `pc is ${bridge.pc}`);
});

check('13 watchpoint add/remove', () => {
  const id = bridge.addWatchpoint({ kind: 'v_register', index: 0 });
  assert(typeof id === 'number', `id is ${typeof id}`);
  const listed = bridge.watchpoints.find((w) => w.id === id);
  assert(listed !== undefined, 'watchpoint not listed');
  assert(listed.kind === 'v_register' && listed.index === 0, `listed as ${JSON.stringify(listed)}`);
  let err = null;
  try {
    bridge.removeWatchpoint(9999);
  } catch (e) {
    err = e;
  }
  assert(err !== null && err.kind === 'value', `expected value error, got ${err?.kind}`);
});

if (failures > 0) {
  console.error(`${failures} assertion(s) failed`);
  process.exit(1);
}
console.log('SMOKE PASS');
