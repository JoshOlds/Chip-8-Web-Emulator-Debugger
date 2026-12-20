# QwenChip8Web — Manual Acceptance Checklist

For the product owner. Automated verification (272 pytest core tests, 66 JS
logic tests, the Node+Pyodide smoke test, and the headless-browser e2e suite)
covers the machine and the wiring; this checklist covers what only a human
using the real app can confirm. Serve the repo (`python3 -m http.server`)
and work through the items in a real browser.

1. **Opcode conformance.** Load `3-corax+.ch8`, Run. The opcode test's pass
   screen appears (same done-bar as the desktop project: full pass of the
   opcode tests under the strict Cowgod profile). Load `4-flags.ch8`, Run →
   pass screen.
2. **Reference games.** Play IBM, Blitz, Pong, Tetris, Space Invaders (and
   the bundled extras) from the ROM list: correct behavior under the Cowgod
   profile, display at 2:1 aspect, integer scaling crisp by default, smooth
   scaling keeps pixel blocks legible at high zoom.
3. **Debugger end to end.** Pause; Step-into advances exactly one instruction
   and refreshes all panels; edit a register, a memory byte, and a timer
   while paused (values apply); attempt the same while running (cells are
   read-only / edits refused); add a breakpoint → Run → halts before the
   instruction with the address in the banner; add a watchpoint on V0 → Run →
   halts with the watchpoint highlighted; disassembly highlights the PC row
   and shows plain-English explanations (reads/writes/flags/effects) on click
   and hover; stack, timers, and keypad views update live.
4. **Speed control.** Slider and numeric entry stay coupled; 0.1× makes games
   visibly slow with timers in sync, turbo speeds up both together; typing
   `0`, `101`, `abc` is rejected with the previous speed kept.
5. **Keyboard.** All 16 mapped keys press/release in games; holding a key
   through browser auto-repeat does not flicker; switching tabs or clicking
   into a debugger field releases every held key (nothing sticks); typing
   hex digits in debugger fields never presses emulator keys.
6. **Settings persistence.** Change speed, scaling, tick rate, sprite
   Y-wrap, and panel layout; reload — all restored. Corrupt the stored value
   (devtools: set `qwenchip8web.settings` to garbage) — reload shows validated
   defaults, no crash.
7. **ROM errors.** Open an empty file and a >3584-byte file — error toasts,
   app keeps running, previous ROM stays loaded.
8. **Empty startup.** Fresh page (cleared storage, no auto-load): blank
   display with the load prompt; Run/Pause/Reset/Step disabled.
9. **Offline / hosting.** With the server running, the page works after a
   hard refresh with no network access (runtime vendored). Deploy the folder
   to any static host and repeat items 1–2 there.

Sign off when all items pass; record the date in the project notes.
