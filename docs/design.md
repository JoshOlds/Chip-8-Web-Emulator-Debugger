# QwenChip8Web — Design

**Status:** Written by the agent for autonomous execution. The product owner delegated this project on 2026-12-19: no OpenSpec governance, no approval gates, keyboard-only, hostable, bundled ROMs kept and publicly redistributable under their recorded third-party terms.
**Date:** 2026-12-19
**Derived from:** QwenChip8 `docs/product-requirements.md` v1 and `docs/architecture.md` (the feature-set parity target), plus the product owner's 2026-12-19 instructions: a new copy of the project, same core feature set, portable and accessible in a web browser; intended for GitHub hosting and public static deployment, subject to the bundled-ROM attribution and redistribution terms documented in `THIRD_PARTY_NOTICES.md`; no touch input; operate autonomously.

---

## 1. Intent and Why

A browser-portable copy of QwenChip8 with the same core feature set: a functional CHIP-8 emulator for playing ROMs and an educational tool for inspecting the emulated machine — Cowgod-faithful core, 64×32 display, ROM loading, QWERTY hex input, uniform speed control, and the full debugger (pause, step-into, register/memory/timer view+edit, disassembly with PC highlight, level-2 opcode explanations, breakpoints, watchpoints, stack, timers/keys), with persisted settings.

The desktop project is Python 3.14 + PySide6 and explicitly scoped to Ubuntu/WSL2 — portability was a v1 non-goal. This project lifts that constraint for the browser: it must run in any evergreen browser, be hostable as static files, and keep the emulator's verified core intact.

## 2. Goals, Non-Goals, Anti-Goals

**Goals:**
- Feature parity with QwenChip8 v1's essential set (requirements §4/§5): core emulation, ROM loading (file + bundled list), display + Run/Pause/Reset, QWERTY input, debugger, opcode explanations, speed control, settings persistence, graceful ROM errors, empty-startup prompt.
- Runs in any evergreen browser (Chrome, Firefox, Safari, Edge); hostable on any static host; works offline once loaded (runtime vendored).
- The emulation core is the **verbatim** Python core from QwenChip8 — unchanged — so the code that passed the desktop suite is the code that runs.
- Same bundled ROM set (Timendus test ROMs + curated games), with provenance README and SHA-256 manifest.

**Non-goals:**
- Touch input (product owner: keyboard only).
- Sound output (deferred in the original; parity means no beep — the sound timer exists in the machine but has no audio).
- Qt docking fidelity: debugger panels are collapsible sidebar panels with persisted open/closed state and order, not floating/dockable windows.
- Accounts, networking beyond fetching static assets and ROMs, theming/palette customization.
- Everything the original deferred: trace/replay, save states, remappable keys, quirk toggles beyond the sprite Y-wrap already in the core, dialects, multiple machines, educational levels 3–4.

**Anti-goals:** no framework, no build step, no speculative abstraction layers; no edits to the copied core; no server-side code.

## 3. Constraints

- **Core fidelity:** `chip8/` (Python core) copied verbatim from QwenChip8, stdlib-only, must pass the copied Qt-free pytest suite unchanged in this repo.
- **Runtime:** Pyodide 0.28.2 (CPython→WASM), vendored into the repo. The core needs only stdlib modules (dataclasses, enum, math, random, collections.abc) — all baked into the Pyodide runtime.
- **Static site:** no server-side code; must be served over HTTP (file:// will not work — Pyodide fetches its runtime and the core sources); any static host works; local run via any static file server.
- **Keyboard only:** physical-key mapping via `event.code` (modifier-stable, like the desktop's Qt physical codes), auto-repeat-stable, release-all on focus loss, no keypad translation while a debugger input has focus.
- **Settings:** persisted in localStorage; boundaries mirror the core validators (speed 0.1–100 finite; tick rate 30–240 Hz int; scaling ∈ {integer, smooth}; sprite Y-wrap bool); corrupt/missing data falls back to defaults.
- **Normative spec:** Cowgod's CHIP-8 Technical Reference (same as the original); the copied core already implements it.
- **Toolchain:** Python 3.14 (pytest 9.2.0, ruff 0.17.7 — same versions as the original) for core tests; Node 24+ (`node --test`) for JS logic tests; vanilla JS ES modules, no build step.
- **Language:** English UI.

## 4. Approaches

Three approaches were evaluated; **Option A chosen** (agent call — the product owner delegated the how).

**Option A — Pyodide (existing Python core in the browser) + vanilla JS UI: CHOSEN.**
- *Advantages:* guarantees "same core feature set" — the verbatim core that passed 638 desktop tests runs in the browser; the core stays readable, educational Python and stays pytest-testable locally in this repo; the core/GUI boundary in the original architecture was designed for exactly this swap (all debug machinery — breakpoints, watchpoints, guarded edits, disassembly, opcode table — lives in the core, so it ports for free); the UI rebuild is required under every option anyway. CHIP-8's load (≤ ~10⁶ instr/s worst case) makes Pyodide's overhead irrelevant.
- *Disadvantages:* ~8.6 MB WASM runtime vendored; must be served over HTTP; a JS↔Python bridge layer with error translation.

**Option B — rewrite the core in TypeScript/JavaScript: rejected.** Smaller and faster with no runtime dependency, but it rewrites ~2,000 lines of verified core and its test suite, risking semantic drift against the parity requirement, and abandons the project's readable-Python-core identity.

**Option C — WASM core in Rust/C + JS UI: rejected.** Best performance ceiling, but a new toolchain and a full rewrite; performance is not a constraint for CHIP-8.

## 5. System Shape

```
┌──────────────────────────── js/ — the only web code ──────────────────────────┐
│ app.js: bootstrap (Pyodide + core load), tick loop, keyboard wiring,          │
│         control wiring, settings apply, halt banner, empty-startup prompt     │
│ bridge.js: Pyodide MEMFS loader + MachineBridge (JS-friendly Machine API,     │
│            Python error translation: RomError/DebugError/ValueError)          │
│ display.js: canvas renderer — integer (nearest-neighbor) and two-stage smooth │
│             scaling, fixed palette #101010/#f0f0f0                            │
│ keyboard.js: event.code → hex keypad map, repeat-stable press/release tracker,│
│              release-all on blur, typing-target isolation                     │
│ controls.js: Run/Pause/Reset/Step enablement state machine, speed binding     │
│ roms.js: manifest parse + load flow (error keeps previous ROM)                │
│ settings.js: localStorage store with validation + corruption fallback         │
│ panels.js + panels/: registers · memory · disassembly(+explanations) · stack  │
│              · timers/keys · breakpoints · watchpoints — collapsible, ordered,│
│              persisted; throttled refresh while running (~10 Hz), instant on  │
│              pause/step/halt/reset/load/edit                                  │
└──────────────┬────────────────────────────────────────────────────────────────┘
               │ MachineBridge (plain JS values, typed errors)
               ▼
┌──────────────────────────── chip8/ — verbatim Python core ────────────────────┐
│ Machine: state · fetch/decode/execute · virtual clock · timers · display      │
│ buffer · keys · breakpoints/watchpoints · step/pause/reset · seeded RNG       │
│ disasm.py + opcode_table.py · rom.py · settings.py · debug.py                 │
└───────────────────────────────────────────────────────────────────────────────┘
 vendor/pyodide/  (Pyodide 0.28.2 runtime)   roms/  (bundled ROMs + roms.json)
```

**Dependency rule (the one hard rule):** the Python core never imports web code; web code talks to the core only through `MachineBridge`. The core is copied unchanged and verified by the copied pytest suite; the bridge is verified by a Node+Pyodide integration smoke test.

## 6. Decisions (agent's calls — correctable)

- Pyodide **0.28.2 vendored** into `vendor/pyodide/` (self-contained, offline-capable); `tools/fetch-pyodide.sh` refreshes it. The npm `pyodide@0.28.2` package is a dev-only dependency for the Node smoke test.
- Core loaded into Pyodide's MEMFS as a real package (`chip8/` tree) and imported via `sys.path`, so relative imports work unchanged.
- Vanilla JS ES modules, no framework, no build step; pure logic kept in DOM-free modules testable with `node --test`.
- Bridge translates Python exceptions to JS `Error` with a `kind` property (`rom` | `debug` | `value` | `runtime`).
- Debugger = collapsible panels in a right sidebar; Step lives in the debugger area (never the main control bar, per spec); halt banner shows state + reason (breakpoint address / triggered watchpoint / waiting-for-key).
- Smooth scaling is two-stage per the gameplay-window spec: nearest-neighbor upscale to an intermediate buffer, then smooth transform to the final rectangle.
- Palette matches the desktop: background `#101010`, foreground `#f0f0f0`.
- Tick loop: `setInterval` at the configured tick rate (default 60 Hz, range 30–240), real dt from `performance.now()` (core clamps at 100 ms); display repaints every tick, debugger panels refresh ~10 Hz while running and instantly on state changes.
- ROM list from a generated `roms/roms.json` manifest (deterministic order, SHA-256 per file) since static hosts have no directory listing.
- Settings JS validators mirror the core's boundaries (constants pinned by tests on both sides); the machine re-validates at apply time, so the mirror cannot silently drift into a wrong effective value.
- Verification: copied pytest suite (core fidelity); `node --test` logic tests; Node+Pyodide integration smoke; best-effort headless-browser e2e (if the build environment allows); manual acceptance checklist for the product owner (mirroring the original's manual acceptance practice).

## 7. Left to the builder

- Exact panel DOM/CSS design, event wiring details, toast/banner wording.
- Whether a headless browser (Playwright) is available in the build environment for e2e checks; if not, the ruling is to rely on Node tests + the manual acceptance checklist.
- Exact Pyodide dist file set the vendored loader needs (captured by `fetch-pyodide.sh`, verified by the smoke test).
