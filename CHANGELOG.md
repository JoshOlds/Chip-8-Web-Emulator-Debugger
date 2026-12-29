# Changelog

All notable changes to QwenChip8Web are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - 2026-12-28

### Added

- Initial public release: a browser-based CHIP-8 emulator with an integrated
  live debugger, running entirely as static files via a vendored Pyodide
  (WebAssembly Python) runtime.
- Bundled library of 12 ROMs (classic games plus Timendus conformance tests),
  with support for loading your own `.ch8`, `.c8`, `.rom`, and `.bin` files.
- Debugger panels for registers, memory, disassembly with plain-English
  opcode explanations, stack, timers/keys, breakpoints, and watchpoints.
