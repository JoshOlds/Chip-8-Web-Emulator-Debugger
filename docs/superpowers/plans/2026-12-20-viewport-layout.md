# Viewport Layout & Display Size Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use subagent-driven-development (recommended) or executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make the play area fit desktop viewports (verified ≥640×480) with an owner-controlled size slider, keep the control bar always visible, and stop disassembly-explanation jitter.

**Architecture:** CSS-only layout containment (fixed-viewport flex column; sidebar scrolls internally; play box = visible space), a size fraction threaded through the existing pure `computeLayout`, a new persisted settings field, and a fixed-height explanation pane. No new modules.

**Tech Stack:** vanilla JS ES modules, CSS, Playwright e2e, node --test.

**Spec:** `docs/superpowers/specs/2026-12-20-viewport-layout-design.md`

## Global Constraints

- No page scrolling at supported desktop viewports (≥640×480, verified by e2e including a resize step); the control bar's full bounding rect stays inside the viewport at those sizes. Below 640×480 the layout degrades (sidebar clips horizontally, control bar may clip vertically) — documented, not a crash.
- The canvas rectangle stays inside the `#screen-wrap` rectangle (never cut off).
- Display size: slider 25–100%, step 5, default 100; persisted as `displaySizePct` (integer 25–100, else default); resizing never changes any other widget's position or size.
- Explanation pane height constant across selections.
- Existing suites stay green: `.venv/bin/pytest`, `node --test web-tests/*.test.mjs`, `node tools/smoke-node.mjs`, e2e.

## Review Focus

1. Ultrawide (3440×1440) and ordinary (1400×900, 1920×1080) viewports: no page scroll, controls visible, canvas inside the wrap.
2. Size slider: effect on canvas size, persistence across reload, no layout shift elsewhere.
3. Explanation pane: identical height for short and long summaries.

---

### Task 1: Layout containment + always-visible controls

**Files:** Modify `css/app.css`; Test `e2e/e2e.test.mjs` (new test)

**Interfaces:** Consumes nothing new. Produces: viewport-fitting layout (CSS only).

- [ ] **Step 1: Write the failing e2e test** — `test('layout fits the viewport and the control bar stays visible')`: pages at 3440×1440 and 1400×900; boot + load `2-ibm-logo.ch8`; assert `document.body.scrollHeight <= window.innerHeight`, `#controls` rect bottom ≤ innerHeight and top ≥ 0, and the canvas rect inside the `#screen-wrap` rect (with 1px tolerance).
- [ ] **Step 2: Run to verify failure** — `PLAYWRIGHT_BROWSERS_PATH=$PWD/.pw-browsers node --test e2e/e2e.test.mjs` → FAIL (scrollHeight 2454 > viewport).
- [ ] **Step 3: Fix the CSS** per the spec §5 decisions: `body { height: 100vh; overflow: hidden; display: flex; flex-direction: column }`; `main { flex: 1; min-height: 0 }` (drop the old min-height); `#game { min-height: 0 }`; `#screen-wrap { min-height: 0; overflow: hidden }`; `#controls { flex: none }`; `#debugger { min-height: 0 }`; `#panels { flex: 1; min-height: 0; overflow-y: auto }`; `#debugger-header { flex: none }`.
- [ ] **Step 4: Run to verify pass** → e2e layout test GREEN; full e2e still green.
- [ ] **Step 5: Commit** — `fix(web): contain layout to the viewport and keep controls visible`

---

### Task 2: Display size control

**Files:** Modify `js/display-geometry.js`, `js/settings.js`, `js/app.js`, `index.html`; Test `web-tests/geometry.test.mjs`, `web-tests/settings.test.mjs`, `e2e/e2e.test.mjs` (new test)

**Interfaces:** Consumes `computeLayout` (Task 3 modules unchanged otherwise). Produces: `computeLayout(boxWidth, boxHeight, mode, fraction = 1)` (fraction clamped to [0.25, 1]; integer: `scale = max(1, floor(baseScale * fraction))`; smooth: fitted rectangle scaled, width = 2 × height); settings field `displaySizePct` (default 100, integer 25–100 else default); `#size-slider` + `#size-value` in the controls row; `renderFrame` applies the fraction.

- [ ] **Step 1: Write failing node tests** — geometry: `computeLayout(800,600,'integer',0.5)` → `{width:384,height:192,scale:6}`; `computeLayout(800,600,'smooth',0.5)` → `{width:400,height:200,scale:200/32}`; fraction 0.1 clamps to 0.25 behavior; fraction 1 identical to current results; width = 2 × height everywhere. Settings: round-trip 50; 10 and 150 fall back to 100; default load includes `displaySizePct: 100`.
- [ ] **Step 2: Run to verify failure** — `node --test web-tests/geometry.test.mjs web-tests/settings.test.mjs` → FAIL.
- [ ] **Step 3: Implement** geometry fraction, settings field, slider markup (`<label class="size-control">Size <input type="range" id="size-slider" min="25" max="100" step="5" value="100"><span id="size-value">100%</span></label>`), app wiring (input → fraction + `persist({ displaySizePct })` + `renderFrame`; initial value from settings), `renderFrame` passes the fraction.
- [ ] **Step 4: Run node tests → pass.**
- [ ] **Step 5: Write the failing e2e test** — `test('display size control resizes the play area and persists')`: boot at 1400×900, load ROM, record canvas width; set `#size-slider` to 50 (dispatch `input`); assert canvas width shrank (< 0.8 × before) and no other control's rect moved; reload; assert slider value 50 and canvas width equal to the 50% width.
- [ ] **Step 6: Run e2e → pass** (full e2e green).
- [ ] **Step 7: Commit** — `feat(web): display size slider with persisted fraction`

---

### Task 3: Fixed-height explanation pane

**Files:** Modify `css/app.css`; Test `e2e/e2e.test.mjs` (new test)

**Interfaces:** Consumes nothing. Produces: `.explanation { height: 7rem; overflow-y: auto }`.

- [ ] **Step 1: Write the failing e2e test** — `test('explanation pane height is stable across selections')`: boot at 1400×900, load ROM, open Disassembly (close others); hover two rows with different summary lengths; assert `.explanation` bounding height identical and the disassembly panel height identical.
- [ ] **Step 2: Run to verify failure** → FAIL (heights differ, measured 105 vs 75 pre-fix).
- [ ] **Step 3: Fix the CSS** — fixed height + internal scroll.
- [ ] **Step 4: Run → pass**; full suites green.
- [ ] **Step 5: Commit** — `fix(web): fixed-height explanation pane stops layout jitter`

---

## Completion

All tasks green → merge `feature/web-port` into `main` (non-fast-forward), verify suites on the merged result, clean up the worktree and branch per finishing-a-development-branch.
