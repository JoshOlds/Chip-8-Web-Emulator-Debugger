# Third-Party Notices

This repository redistributes ROM files obtained from third-party CHIP-8
collections and test suites. Their use and attribution are documented below.
The original QwenChip8Web source and documentation are licensed under the
[MIT License](LICENSE). The MIT license applies to this project's original
code and documentation; it does not replace the licenses or redistribution
terms for bundled ROM files or third-party vendored dependencies.

This notice is a redistribution summary, not legal advice.

## Timendus CHIP-8 test suite

The following files came from the
[Timendus/chip8-test-suite](https://github.com/Timendus/chip8-test-suite):

- `roms/1-chip8-logo.ch8`
- `roms/2-ibm-logo.ch8`
- `roms/3-corax+.ch8`
- `roms/4-flags.ch8`
- `roms/6-keypad.ch8`

The upstream project explicitly licenses the suite under the GNU General
Public License version 3 (GPL-3.0). The license applies to the test-suite ROM
distribution; each file was copied unchanged from the upstream `bin/` directory
and the upstream source links and attribution are retained in
[`roms/README.md`](roms/README.md).

- [GPL-3.0 license text](roms/LICENSES/TIMENDUS-CHIP8-TEST-SUITE-GPL-3.0.txt)
- [Upstream `LICENSE`](https://github.com/Timendus/chip8-test-suite/blob/main/LICENSE)

### corax89 adaptation

`roms/3-corax+.ch8` is Timendus' adaptation of corax89's CHIP-8 opcode test.
The upstream [corax89/chip8-test-rom](https://github.com/corax89/chip8-test-rom)
source and license are MIT-licensed.

- [MIT license text](roms/LICENSES/CORAX89-MIT.txt)
- [Upstream license](https://github.com/corax89/chip8-test-rom/blob/master/LICENSE)

The adapted, Timendus-issued ROM is included as part of the GPL-3.0-licensed
Timendus suite. Copyright in the classic IBM-logo program was not established
by the upstream project; Timendus attributes it as an old, unattributed ROM.

## Revival Studios CHIP-8 Program Pack

The following original, unmodified ROM files came from the
[kripod/chip8-roms](https://github.com/kripod/chip8-roms) mirror of the
Revival Studios CHIP-8 Program Pack:

- `roms/Blitz [David Winter].ch8`
- `roms/Lunar Lander (Udo Pernisz, 1979).ch8`
- `roms/Pong [Paul Vervalin, 1990].ch8`
- `roms/Slide [Joyce Weisbecker].ch8`
- `roms/Space Invaders [David Winter].ch8`
- `roms/Tetris [Fran Dachille, 1991].ch8`
- `roms/Wall [David Winter].ch8`

The upstream pack README says: "This package can be freely distributed in its
original form." We retain the original filenames and byte content for each
bundled game and do not modify or repackage the individual ROM binaries.

- [Redistribution notice](roms/LICENSES/REVIVAL-STUDIOS.txt)
- [Upstream pack README](https://raw.githubusercontent.com/kripod/chip8-roms/master/README)
- [Upstream source mirror](https://github.com/kripod/chip8-roms)

The individual works remain the property of their respective authors. Per-game
attribution and hashes are listed in [`roms/README.md`](roms/README.md).
