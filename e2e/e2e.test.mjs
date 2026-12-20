// e2e/e2e.test.mjs — headless browser end-to-end checks for the assembled
// application. Prerequisite: a static server serving the repo root at
// http://127.0.0.1:8017 (python3 -m http.server 8017). Run with the vendored
// browser cache: PLAYWRIGHT_BROWSERS_PATH=$PWD/.pw-browsers node --test e2e/

import { test } from 'node:test';
import assert from 'node:assert/strict';
import { chromium } from 'playwright';

const URL = 'http://127.0.0.1:8017/index.html';

async function waitReady(page) {
  await page.waitForFunction(
    () => document.getElementById('status').textContent === 'Ready',
    null,
    { timeout: 60000 },
  );
  // The debug hook is assigned after the (async) ROM manifest fetch.
  await page.waitForFunction(() => window.__qwenchip8Web !== undefined, null, { timeout: 10000 });
}

async function boot(page) {
  await page.goto(URL);
  await waitReady(page);
  await page.selectOption('#rom-list', '2-ibm-logo.ch8');
  await page.waitForFunction(
    () => document.getElementById('prompt').hidden === true,
    null,
    { timeout: 10000 },
  );
}

test('the app boots, plays a ROM, and the debugger works end to end', async () => {
  const browser = await chromium.launch({ headless: true });
  const page = await browser.newPage();
  const errors = [];
  page.on('pageerror', (e) => errors.push(String(e)));
  try {
    await page.goto(URL);
    await waitReady(page);
    assert.deepEqual(errors, [], `page errors: ${errors.join('; ')}`);

    // Empty startup: prompt visible, controls disabled, NO ROM banner.
    assert.ok(await page.locator('#prompt').isVisible());
    assert.ok(await page.locator('#run').isDisabled());
    assert.ok(await page.locator('#reset').isDisabled());
    assert.ok(await page.locator('#step').isDisabled());
    assert.equal(await page.locator('#status-reason').textContent(), 'NO ROM');

    // The bundled ROM list is populated from the manifest.
    assert.ok((await page.locator('#rom-list option').count()) >= 12);

    // Load the IBM logo from the bundled list.
    await page.selectOption('#rom-list', '2-ibm-logo.ch8');
    await page.waitForFunction(
      () => document.getElementById('prompt').hidden === true,
      null, { timeout: 10000 },
    );
    assert.ok(await page.locator('#run').isEnabled());
    assert.ok(await page.locator('#step').isEnabled());
    assert.equal(await page.locator('#status-reason').textContent(), 'PAUSED');

    // Step-into advances exactly one instruction (0x200 CLS -> 0x202).
    const pcBefore = await page.evaluate(() => window.__qwenchip8Web.bridge.pc);
    assert.equal(pcBefore, 0x200);
    await page.click('#step');
    const pcAfter = await page.evaluate(() => window.__qwenchip8Web.bridge.pc);
    assert.equal(pcAfter, 0x202);

    // Register editing while paused.
    await page.evaluate(() => window.__qwenchip8Web.registry.open('registers'));
    const v0Input = page.locator('.registers input').first();
    await v0Input.fill('42');
    await v0Input.press('Tab');
    const v0 = await page.evaluate(() => window.__qwenchip8Web.bridge.vRegisters[0]);
    assert.equal(v0, 0x42);

    // Run: the display lights up (the IBM logo draws).
    await page.click('#run');
    await page.waitForFunction(
      () => document.getElementById('status-reason').textContent.startsWith('RUNNING'),
      null, { timeout: 5000 },
    );
    await page.waitForTimeout(1500);
    const litPixels = await page.evaluate(() => {
      const canvas = document.getElementById('screen');
      const data = canvas.getContext('2d').getImageData(0, 0, canvas.width, canvas.height).data;
      let count = 0;
      for (let i = 0; i < data.length; i += 4) {
        if (data[i] === 240 && data[i + 1] === 240 && data[i + 2] === 240) count += 1;
      }
      return count;
    });
    assert.ok(litPixels > 0, 'no lit pixels after running the IBM logo');

    // Pause, then halt at a breakpoint on the next instruction.
    await page.click('#pause');
    await page.waitForFunction(
      () => document.getElementById('status-reason').textContent === 'PAUSED',
      null, { timeout: 5000 },
    );
    await page.evaluate(() => {
      const api = window.__qwenchip8Web;
      api.bridge.setPc(0x200);
      api.bridge.addBreakpoint(0x202);
      api.registry.open('breakpoints');
    });
    await page.click('#run');
    await page.waitForFunction(
      () => document.getElementById('status-reason').textContent.includes('BREAKPOINT'),
      null, { timeout: 5000 },
    );
    const haltedPc = await page.evaluate(() => window.__qwenchip8Web.bridge.pc);
    assert.equal(haltedPc, 0x202);
    assert.ok(await page.locator('#run').isEnabled());

    // Regression: the Step button's enablement must not freeze when the
    // Disassembly panel is closed (refreshAll only refreshes open panels).
    await page.evaluate(() => window.__qwenchip8Web.registry.close('disassembly'));
    assert.ok(await page.locator('#step').isEnabled(), 'Step should be enabled while paused with a ROM');
    await page.click('#run');
    await page.waitForFunction(
      () => document.getElementById('status-reason').textContent.startsWith('RUNNING'),
      null,
      { timeout: 5000 },
    );
    assert.ok(
      await page.locator('#step').isDisabled(),
      'Step stayed enabled while running with the Disassembly panel closed',
    );
    await page.click('#pause');
    await page.waitForFunction(
      () => document.getElementById('status-reason').textContent === 'PAUSED',
      null,
      { timeout: 5000 },
    );

    // Keyboard: a mapped physical key changes the machine's key state.
    await page.keyboard.down('KeyQ');
    const keyDown = await page.evaluate(() => window.__qwenchip8Web.bridge.keys[4]);
    await page.keyboard.up('KeyQ');
    const keyUp = await page.evaluate(() => window.__qwenchip8Web.bridge.keys[4]);
    assert.equal(keyDown, true);
    assert.equal(keyUp, false);

    // Settings persist across reloads.
    await page.evaluate(() => {
      localStorage.setItem('qwenchip8web.settings', JSON.stringify({ speed: 3.5 }));
    });
    await page.reload();
    await waitReady(page);
    const speedValue = await page.evaluate(() => window.__qwenchip8Web.bridge.speed);
    assert.equal(speedValue, 3.5);

    assert.deepEqual(errors, [], `page errors: ${errors.join('; ')}`);
  } finally {
    await browser.close();
  }
});

test('layout fits the viewport and the control bar stays visible', async () => {
  const browser = await chromium.launch({ headless: true });
  try {
    for (const [width, height] of [[3440, 1440], [1920, 1080], [1400, 900], [800, 500], [640, 480]]) {
      const page = await browser.newPage({ viewport: { width, height } });
      await boot(page);
      const metrics = await page.evaluate(() => {
        const canvas = document.getElementById('screen').getBoundingClientRect();
        const wrap = document.getElementById('screen-wrap').getBoundingClientRect();
        const controls = document.getElementById('controls').getBoundingClientRect();
        return {
          scrollH: document.body.scrollHeight,
          scrollW: document.body.scrollWidth,
          innerH: window.innerHeight,
          innerW: window.innerWidth,
          canvas: [canvas.top, canvas.bottom],
          wrap: [wrap.top, wrap.bottom],
          controls: [controls.top, controls.bottom],
        };
      });
      const where = `at ${width}x${height}`;
      assert.ok(
        metrics.scrollH <= metrics.innerH + 1,
        `page scrolls ${where}: scrollHeight ${metrics.scrollH} > ${metrics.innerH}`,
      );
      assert.ok(
        metrics.scrollW <= metrics.innerW + 1,
        `page scrolls horizontally ${where}: scrollWidth ${metrics.scrollW} > ${metrics.innerW}`,
      );
      assert.ok(
        metrics.controls[1] <= metrics.innerH + 1 && metrics.controls[0] >= -1,
        `control bar not fully visible ${where}: ${JSON.stringify(metrics.controls)}`,
      );
      assert.ok(
        metrics.canvas[0] >= metrics.wrap[0] - 1 && metrics.canvas[1] <= metrics.wrap[1] + 1,
        `canvas cut off by the wrap ${where}: ${JSON.stringify(metrics.canvas)} vs ${JSON.stringify(metrics.wrap)}`,
      );
      await page.close();
    }

    // Resize step: the layout must recompute cleanly when the window changes.
    {
      const page = await browser.newPage({ viewport: { width: 3440, height: 1440 } });
      await boot(page);
      for (const [width, height] of [[1400, 900], [3440, 1440], [800, 500]]) {
        await page.setViewportSize({ width, height });
        await page.waitForTimeout(250);
        const metrics = await page.evaluate(() => {
          const canvas = document.getElementById('screen').getBoundingClientRect();
          const wrap = document.getElementById('screen-wrap').getBoundingClientRect();
          const controls = document.getElementById('controls').getBoundingClientRect();
          return {
            scrollH: document.body.scrollHeight,
            innerH: window.innerHeight,
            canvas: [canvas.top, canvas.bottom],
            wrap: [wrap.top, wrap.bottom],
            controls: [controls.top, controls.bottom],
          };
        });
        const where = `after resize to ${width}x${height}`;
        assert.ok(
          metrics.scrollH <= metrics.innerH + 1,
          `page scrolls ${where}: ${metrics.scrollH} > ${metrics.innerH}`,
        );
        assert.ok(
          metrics.controls[1] <= metrics.innerH + 1,
          `control bar not fully visible ${where}`,
        );
        assert.ok(
          metrics.canvas[0] >= metrics.wrap[0] - 1 && metrics.canvas[1] <= metrics.wrap[1] + 1,
          `canvas cut off ${where}`,
        );
      }
      await page.close();
    }
  } finally {
    await browser.close();
  }
});

test('display size control resizes the play area and persists', async () => {
  const browser = await chromium.launch({ headless: true });
  try {
    const page = await browser.newPage({ viewport: { width: 1400, height: 900 } });
    await boot(page);
    const before = await page.evaluate(() => document.getElementById('screen').width);
    const controlsBefore = await page.evaluate(() => {
      const r = document.getElementById('speed-slider').getBoundingClientRect();
      return [r.left, r.top];
    });
    await page.evaluate(() => {
      const slider = document.getElementById('size-slider');
      slider.value = '50';
      slider.dispatchEvent(new Event('input', { bubbles: true }));
    });
    await page.waitForTimeout(200);
    const after = await page.evaluate(() => document.getElementById('screen').width);
    assert.ok(after < before * 0.8, `canvas did not shrink: ${before} -> ${after}`);
    const controlsAfter = await page.evaluate(() => {
      const r = document.getElementById('speed-slider').getBoundingClientRect();
      return [r.left, r.top];
    });
    assert.deepEqual(controlsAfter, controlsBefore, 'resizing moved other controls');
    await page.reload();
    await waitReady(page);
    const sliderValue = await page.evaluate(() => document.getElementById('size-slider').value);
    const reloaded = await page.evaluate(() => document.getElementById('screen').width);
    assert.equal(sliderValue, '50', 'size did not persist across reload');
    assert.equal(reloaded, after, 'reloaded canvas differs from resized canvas');
  } finally {
    await browser.close();
  }
});

test('explanation pane height is stable across selections', async () => {
  const browser = await chromium.launch({ headless: true });
  try {
    const page = await browser.newPage({ viewport: { width: 1400, height: 900 } });
    await boot(page);
    await page.evaluate(() => {
      const api = window.__qwenchip8Web;
      api.registry.open('disassembly');
      for (const id of ['registers', 'memory', 'stack', 'timers-keys', 'breakpoints', 'watchpoints']) {
        api.registry.close(id);
      }
    });
    await page.waitForTimeout(300);
    const heights = await page.evaluate(async () => {
      const rows = [...document.querySelectorAll('.disasm-table tr')];
      const explain = document.querySelector('.explanation');
      const panel = document.querySelector('.panel[data-panel="disassembly"]');
      const out = [];
      for (const idx of [5, 16, 25]) {
        const row = rows[idx];
        if (!row) continue;
        row.dispatchEvent(new MouseEvent('mouseenter', { bubbles: true }));
        await new Promise((resolve) => setTimeout(resolve, 120));
        out.push({
          explainH: Math.round(explain.getBoundingClientRect().height),
          panelH: Math.round(panel.getBoundingClientRect().height),
        });
      }
      return out;
    });
    assert.ok(heights.length >= 2, 'not enough disassembly rows to compare');
    const first = heights[0];
    for (const h of heights) {
      assert.equal(h.explainH, first.explainH, `explanation height varies: ${JSON.stringify(heights)}`);
      assert.equal(h.panelH, first.panelH, `panel height varies: ${JSON.stringify(heights)}`);
    }
  } finally {
    await browser.close();
  }
});
