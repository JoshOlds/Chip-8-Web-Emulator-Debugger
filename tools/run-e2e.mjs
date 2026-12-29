// tools/run-e2e.mjs — run the Playwright e2e suite against a static server.
// Run from the repo root: npm run test:e2e
// Starts `python3 -m http.server 8017` in the repo root, waits until
// /index.html answers, runs `node --test e2e/`, then stops the server.
// Locally, point Playwright at the vendored browser cache first:
//   PLAYWRIGHT_BROWSERS_PATH=$PWD/.pw-browsers npm run test:e2e
import { spawn } from 'node:child_process';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const repoRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const PORT = 8017;
const URL = `http://127.0.0.1:${PORT}/index.html`;

const server = spawn('python3', ['-m', 'http.server', String(PORT)], {
  cwd: repoRoot,
  stdio: 'ignore',
});

async function waitForServer(timeoutMs = 15000) {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    try {
      const res = await fetch(URL);
      if (res.ok) return;
    } catch {
      // Server not up yet.
    }
    await new Promise((resolve) => setTimeout(resolve, 200));
  }
  throw new Error(`static server did not start at ${URL}`);
}

let code = 1;
try {
  await waitForServer();
  code = await new Promise((resolve) => {
    const child = spawn('node', ['--test', 'e2e/e2e.test.mjs'], {
      cwd: repoRoot,
      stdio: 'inherit',
    });
    child.on('exit', (exitCode) => resolve(exitCode ?? 1));
  });
} catch (err) {
  console.error(`FAIL ${err.message}`);
} finally {
  server.kill();
}
process.exit(code);
