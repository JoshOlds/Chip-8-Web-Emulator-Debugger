# QwenChip8Web

QwenChip8Web is a browser-portable CHIP-8 emulator: a web copy of the
[QwenChip8](../QwenChip8) desktop emulator with the same core feature set. It
runs in any evergreen browser, is hostable as plain static files, and keeps
the verified emulation core intact — the Python core is copied verbatim from
QwenChip8 and runs in the browser via [Pyodide](https://pyodide.org) (CPython
compiled to WebAssembly).

## Features

- **Emulation core** faithful to Cowgod's CHIP-8 Technical Reference (the
  verbatim QwenChip8 core: CPU, registers, 4 KB RAM, 16-level stack, timers,
  64×32 display, 16-key input, seeded RNG).
- **Display**: 64×32 at 2:1 aspect, integer (crisp) and smooth (two-stage
  resampled) scaling, fixed two-color palette.
- **ROM loading**: a bundled library (12 ROMs, listed from a SHA-256
  manifest) plus opening any `.ch8`/`.c8`/`.rom`/`.bin` file from disk;
  invalid or oversized ROMs produce a graceful error and keep the previous
  ROM.
- **Controls**: Run / Pause / Reset, plus debug-only Step-into (paused, with
  a ROM).
- **Keyboard input**: standard QWERTY→hex mapping (keyboard only; no touch).
- **Speed control**: slider + numeric entry (0.1×–100×) scaling CPU and
  timers uniformly.
- **Debugger**: registers (V0–VF, I, PC), 4 KB memory view, disassembly with
  PC highlight and plain-English opcode explanations (level 2), 16-level
  stack, delay/sound timers and live keypad state, breakpoints, watchpoints.
  Register/memory/timer edits apply only while paused.
- **Settings persistence**: speed, scaling mode, GUI tick rate, sprite
  Y-wrap quirk, and debugger panel layout survive reloads (localStorage);
  corrupt stored data falls back to validated defaults.

## Quick start

No build step. Serve the repository with any static file server:

```bash
python3 -m http.server 8000
```

Then open <http://localhost:8000>. The emulator runtime loads once (the
vendored Pyodide WebAssembly runtime is ~11 MB) and is cached by the browser
afterwards.

`file://` does not work: the runtime and core sources must be served over
HTTP.

**Viewport support:** desktop viewports ≥640×480 (verified by the e2e suite,
including window-resize steps). Below that the layout degrades: the
fixed-width debugger sidebar clips horizontally and the control bar can clip
vertically; nothing crashes.

## Hosting

The site is pure static files — drop it on any static host (GitHub Pages,
Netlify, nginx, object storage, …). The Pyodide runtime is vendored under
`vendor/pyodide/`, so the deployment is self-contained and keeps working
offline once loaded; no CDN or server-side code is required.

## Keyboard controls

The CHIP-8 hexadecimal keypad maps to standard QWERTY positions by physical
key (Shift/Ctrl do not change the mapping):

```text
1 2 3 4     →     1 2 3 C
Q W E R     →     4 5 6 D
A S D F     →     7 8 9 E
Z X C V     →     A 0 B F
```

Held keys are auto-repeat-stable, and every held key is released when the
page loses focus. Keys typed into debugger fields never reach the emulator.

## ROMs

The bundled library lives in `roms/` (Timendus conformance ROMs plus the
curated game set; provenance and SHA-256 values in `roms/README.md` and
`roms/roms.json`). Licensing was settled for internal use in the original
project; **review it before sharing this build publicly**.

## Development

Requirements: Python 3.14+, Node 24+.

```bash
# Core (Python) tests — 272 tests
python3.14 -m venv .venv
.venv/bin/pip install pytest==9.2.0 ruff==0.17.7
.venv/bin/pytest

# JS logic tests
npm test                      # node --test web-tests/*.test.mjs

# Bridge integration smoke (Node + Pyodide)
npm run smoke

# Refresh the vendored Pyodide runtime / regenerate the ROM manifest
bash tools/fetch-pyodide.sh
python3 tools/make-roms-manifest.py

# End-to-end browser tests (headless Chromium via Playwright)
npm install                   # includes playwright
npx playwright install chromium
python3 -m http.server 8017 & # serve the repo root
PLAYWRIGHT_BROWSERS_PATH=$PWD/.pw-browsers node --test e2e/e2e.test.mjs
```

## Project layout

```text
index.html, css/app.css   the static shell
js/app.js                 bootstrap + wiring (tick loop, keyboard, controls)
js/bridge.js              Pyodide MEMFS loader + MachineBridge (JS↔Python API)
js/panels/                debugger panels (registers, memory, disassembly, …)
js/                       DOM-free logic modules (keyboard, geometry, settings, …)
chip8/                    the emulation core — verbatim QwenChip8 core (see note)
roms/                     bundled ROMs + roms.json manifest
vendor/pyodide/           vendored Pyodide 0.28.2 runtime
tests/                    Python core tests (pytest)
web-tests/                JS logic tests (node --test)
e2e/                      headless-browser end-to-end tests
docs/                     design doc + manual acceptance checklist
```

## Note on the emulation core

`chip8/` is a verbatim copy of the QwenChip8 core with one documented
addition: `from __future__ import annotations` in `chip8/core/debug.py`.
Every Pyodide release (through 0.29.x) ships Python 3.13, and `WatchTarget`'s
class-body methods annotate their return type as `WatchTarget` — a forward
reference that needs Python 3.14's deferred annotation evaluation (PEP 649).
The shim is behavior-preserving (nothing in the core introspects annotations
at runtime) and harmless on 3.14: the pytest suite passes on both. The
Node smoke test verifies the core under Pyodide's 3.13.

## Docs

- `docs/design.md` — intent, goals, constraints, approaches, decisions.
- `docs/manual-acceptance.md` — the owner acceptance checklist.
