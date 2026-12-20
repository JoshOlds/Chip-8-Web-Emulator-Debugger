# Viewport Layout & Display Size — Design

**Status:** Approaches chosen by the product owner 2026-12-20 (layout fix + size slider; fixed-height explanation pane), plus the owner's addition: the bottom control bar must always be visible without scrolling. Implemented autonomously per the owner's instruction.
**Date:** 2026-12-20
**Derived from:** owner feedback on QwenChip8Web (ultrawide cutoff, disassembly jitter, controls visibility); measured probes: canvas 2944×1472 at a 3440×1440 viewport (taller than the screen); page scrollHeight 2454; explanation pane 105px vs 75px across selections.

---

## 1. Intent

Three owner-requested changes to the web app's layout behavior:

1. The gameplay area must fit the visible viewport on any monitor (including ultrawide), and the owner must be able to resize it without affecting the rest of the GUI.
2. The disassembly explanation pane must not change the surrounding layout as instruction summaries vary in length.
3. The Run/Pause/Reset/speed/ROM control bar must always be visible without scrolling.

## 2. Root causes (measured)

- The debugger sidebar is uncapped; with panels open it is ~2,300px tall and `main` stretches both columns to match, so the play box exceeds the viewport. The canvas's intrinsic size then feeds back into the box (flex items don't shrink below content), growing the page to ~2,450px — the cutoff.
- There is no user control over display size; the display always fills its box.
- `.explanation` has no height cap, so its content length reflows the disassembly panel and everything around it.

## 3. Goals / Non-goals

**Goals:** play area fits desktop viewports ≥640×480 (the verified range); owner-controlled display size (25–100% of the available box) persisted in settings; control bar always visible; explanation pane height constant; no page scrolling at supported viewports; rest of the GUI unchanged by resizing. Below 640×480 the layout degrades gracefully — the fixed-width sidebar clips horizontally and the control bar can clip vertically — documented, never a crash.

**Non-goals:** touch input; draggable column divider; overlay zoom buttons; per-panel height standardization beyond the explanation pane; theming.

## 4. Approaches

**Layout (owner picked A):** cap the sidebar to the viewport (internal scroll), make the play box exactly the visible space (`min-height: 0`, `overflow: hidden` on the wrap; `body` a fixed-viewport flex column with `overflow: hidden`), keep the control bar as a non-flexible row so it can never be pushed out. Alternatives rejected: draggable divider (resizes the debugger too, doesn't fix vertical cutoff); overlay −/+ buttons (less discoverable).

**Display size (owner picked slider):** a "Size" slider (25–100%, step 5) in the controls row beside Speed, same slider pattern as speed; the fraction scales the fitted layout (integer mode floors the integer scale to stay crisp; smooth mode scales the 2:1 rectangle); persisted as `displaySizePct`. Alternatives rejected: corner overlay buttons; canvas-corner drag handle.

**Explanation pane (owner picked fixed height):** `.explanation` gets a fixed height with internal scrolling. Alternatives rejected: fixed heights for all panel bodies (scrollbars where content currently fits); separate fixed dock (layout restructuring for no payoff).

## 5. Decisions (agent's calls)

- Size slider range 25–100%, step 5, default 100%; settings field `displaySizePct` validated to integer 25–100, else default.
- Integer scaling at a fraction floors the base integer scale (crisp pixels at any size); smooth scaling scales the fitted rectangle and keeps width = 2 × height.
- Explanation pane fixed at 7rem with `overflow-y: auto`.
- `body { height: 100vh; overflow: hidden }`; `main { flex: 1; min-height: 0 }`; `#screen-wrap { min-height: 0; overflow: hidden }`; `#panels { flex: 1; min-height: 0; overflow-y: auto }`; `#controls { flex: none }`.
- Verification: e2e regression tests at 3440×1440, 1920×1080, 1400×900, 800×500, and 640×480 plus a resize step (no page scroll in either axis, controls in viewport, canvas inside the wrap, size slider effect + persistence, constant explanation height) plus node tests for the new geometry/settings behavior. Supported viewport range is ≥640×480 desktop; below that the layout degrades as described in §3.

## 6. Left to the builder

Exact CSS values within the above; slider markup placement; e2e tolerances.
