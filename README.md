# QwenChip8Web

**Try it online:** [GitHub Pages — QwenChip8Web](https://josholds.github.io/Chip-8-Web-Emulator-Debugger/)

**QwenChip8Web** is a browser-based [CHIP-8](https://en.wikipedia.org/wiki/CHIP-8) emulator with a built-in interactive debugger. It runs directly in any modern desktop web browser as plain static files — with no build step, no backend server, and no external CDN required.

> This entire application was created with **Qwen4-35b-A3b**.

![QwenChip8Web running Timendus' CHIP-8 test suite with the debugger sidebar open](docs/Screenshot.png)

## What It Does

- **Accurate CHIP-8 emulation** following Cowgod's CHIP-8 Technical Reference: 64×32 monochrome display, 4 KB memory, registers (`V0`–`VF`, `I`, `PC`), 16-level stack, delay/sound timers, and 16-key hexadecimal keypad.
- **Ready-to-play ROM library**: includes 12 bundled ROMs (7 classic games plus 5 Timendus conformance test ROMs) and supports opening your own `.ch8`, `.c8`, `.rom`, or `.bin` files from disk.
- **Playback & display controls**: **Run**, **Pause**, and **Reset**, adjustable speed (`0.1×`–`100×`), display **Size** slider (`25%`–`100%`), crisp **Integer** or **Smooth** scaling, configurable GUI tick rate (`30`–`240 Hz`), and a **Sprite Y-wrap quirk** toggle. Preferences are saved automatically in your browser.
- **Integrated live debugger**: toggleable panels for **Registers**, **Memory**, **Disassembly** (with plain-English opcode explanations), **Stack**, **Timers & Keys**, **Breakpoints**, and **Watchpoints**, plus single-instruction **Step** execution and live editing while paused.
- **Self-contained & offline-capable**: ships with a bundled WebAssembly Python runtime ([Pyodide](https://pyodide.org)) in `vendor/pyodide/`, so once loaded in your browser it continues working offline.

## Download and Launch

No build step or package installation is needed to run the emulator.

### 1. Download the project

Choose either option:

- **Download ZIP:** Download the repository archive (for example, **Code → Download ZIP** on the repository page), extract it, and open a terminal inside the extracted `QwenChip8Web` folder.
- **Clone with Git:**
  ```bash
  git clone <repository-url>
  cd QwenChip8Web
  ```

### 2. Start a local web server

Because browsers restrict loading WebAssembly modules and local ROM files over `file://`, opening `index.html` directly from your file manager will not work. Instead, serve the project folder with any local static web server:

- **Python 3** (macOS / Linux):
  ```bash
  python3 -m http.server 8000
  ```
- **Python 3** (Windows):
  ```powershell
  py -m http.server 8000
  ```
- **Node.js** (alternative if you do not have Python):
  ```bash
  npx --yes http-server -p 8000
  ```
- **VS Code** (alternative): Open the `QwenChip8Web` folder in VS Code and launch `index.html` using the **Live Server** extension.

### 3. Open the emulator in your browser

Navigate to:

<http://localhost:8000>

On first launch, the status bar at the top left displays `Starting emulator…` for a few seconds while the bundled ~11 MB WebAssembly runtime loads, then switches to **Ready**. Your browser caches the runtime for faster startup next time.

> **Browser & viewport requirements:** Works in any modern desktop browser (Chrome, Firefox, Edge, Safari) with a viewport of at least `640×480` and a physical keyboard (touch controls are not provided).

## How to Use

### Loading and playing a ROM

1. Choose a bundled game or test ROM from the **ROM** dropdown, or click **Open ROM…** to load any `.ch8`, `.c8`, `.rom`, or `.bin` file from your computer.
2. Click **Run** to start execution. *(Loaded ROMs start paused at `0x200` so you can either jump straight into playing or inspect the program first.)*
3. Use the bottom control bar to adjust your session:
   - **Run / Pause / Reset** — control execution or restart the current ROM.
   - **Speed (`0.1×`–`100×`)** — slow down or speed up both CPU execution and timers together.
   - **Size (`25%`–`100%`)** — resize the CHIP-8 screen within the viewport.
   - **Settings…** — choose **Integer (crisp)** or **Smooth** display scaling, set the GUI tick rate (`30`–`240 Hz`), or toggle the **Sprite Y-wrap quirk** (kept off by default so bottom-edge sprites clip cleanly).

### Keyboard controls

The original CHIP-8 16-key hexadecimal keypad maps to the left side of a standard QWERTY keyboard by physical key position (holding Shift or Ctrl does not alter the mapping):

```text
Keyboard        CHIP-8 Keypad
1 2 3 4    →    1 2 3 C
Q W E R    →    4 5 6 D
A S D F    →    7 8 9 E
Z X C V    →    A 0 B F
```

- Held keys ignore OS key-repeat flicker and are automatically released if the browser tab loses focus.
- Typing into any debugger input field never triggers gameplay keys.

### Using the debugger

The **Debugger** sidebar on the right lets you inspect and modify the virtual machine as programs run:

- Use the checkboxes at the top of the sidebar to show or hide **Registers**, **Memory**, **Disassembly**, **Stack**, **Timers & Keys**, **Breakpoints**, and **Watchpoints**.
- Click **Pause**, then **Step** to execute one instruction at a time while watching the disassembly view and plain-English opcode explanations update.
- While paused, you can edit register values, memory bytes, and timers directly.

### Bundled ROMs

The `roms/` directory includes 12 ready-to-run programs:

- **Games:** *Blitz*, *Lunar Lander*, *Pong*, *Slide*, *Space Invaders*, *Tetris*, and *Wall*.
- **Conformance & logo tests:** Timendus' CHIP-8 test suite (`1-chip8-logo`, `2-ibm-logo`, `3-corax+`, `4-flags`, `6-keypad`).

See [roms/README.md](roms/README.md) for authorship and SHA-256 checksums, and
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) for redistribution terms and
license links. The bundled Timendus test ROMs are distributed under GPL-3.0,
the revival-pack game ROMs are distributed under the pack's published
"freely distributable in its original form" notice, and all original ROM
filenames and bytes are retained.

## Hosting Online

Because the app consists entirely of static files with the Pyodide runtime vendored in `vendor/pyodide/`, you can deploy the repository folder directly to any static hosting provider — such as GitHub Pages, Netlify, Cloudflare Pages, or nginx — without a build step or server-side code.

### GitHub Pages

This repository includes [`.github/workflows/deploy-pages.yml`](.github/workflows/deploy-pages.yml), which assembles and deploys only the browser app assets:

1. Push `main` to GitHub or run the **Deploy to GitHub Pages** workflow manually.
2. In the repository on GitHub, open **Settings → Pages**.
3. Set **Source** to **GitHub Actions**.

The workflow deploys `index.html`, `css/`, `js/`, `chip8/`, `roms/`, and `vendor/pyodide/` to the GitHub Pages artifact. It also adds `.nojekyll` so GitHub does not run Jekyll over the application files.

## License

The original QwenChip8Web source and documentation are licensed under the
[MIT License](LICENSE). This MIT license does not replace the third-party
licenses or redistribution terms for bundled ROM files and vendored
dependencies. See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) and
[roms/README.md](roms/README.md) for details.

## Development & Tests

If you want to modify the emulator or run its test suites (requires Python 3.14+ and Node.js 24+):

```bash
# Python core tests
python3.14 -m venv .venv
.venv/bin/pip install pytest==9.2.0 ruff==0.17.7
.venv/bin/pytest

# JavaScript unit tests and Node/Pyodide smoke test
npm test
npm run smoke
```

Additional project documentation is available in [docs/design.md](docs/design.md) and [docs/manual-acceptance.md](docs/manual-acceptance.md).
