# ROMs

CHIP-8 ROMs bundled with the repository, in two categories:

- **Test ROMs** — from the Timendus chip8-test-suite, used for headless
  core conformance regressions.
- **Gameplay ROMs** — the curated library for the `main-window` change
  (Phase 3; design decision 11): the five required titles from
  architecture decision record #8, each verified against the strict Cowgod
  profile before inclusion.

## Test ROMs

All test ROMs were acquired from the
[Timendus chip8-test-suite](https://github.com/Timendus/chip8-test-suite)
repository, `bin/` directory (default branch `main`):

- `bin/1-chip8-logo.ch8` — splash logo smoke test
- `bin/2-ibm-logo.ch8` — IBM logo smoke test (also the "IBM" gameplay
  title; see below)
- `bin/3-corax+.ch8` — opcode conformance test (all standard opcodes)
- `bin/4-flags.ch8` — flag-behavior conformance test
- `bin/6-keypad.ch8` — keypad conformance test (Ex9E, ExA1, and Fx0A
  sub-tests selected by the value at 0x1FF)

The first four were acquired on 2026-12-15; `6-keypad.ch8` was acquired on
2026-12-16 for the `timing-speed` regressions, once Phase 2 provided the
memory-write seam (guarded edits) and the clocked runner with scripted key
events it needs.

Raw download URLs:
`https://raw.githubusercontent.com/Timendus/chip8-test-suite/main/bin/<file>`

### License and attribution (test ROMs)

The Timendus `chip8-test-suite` repository explicitly licenses the suite under
GNU GPL-3.0. This project redistributes the five selected, unchanged suite ROM
binaries as part of the public GitHub project and keeps the upstream GPL text
at [`LICENSES/TIMENDUS-CHIP8-TEST-SUITE-GPL-3.0.txt`](LICENSES/TIMENDUS-CHIP8-TEST-SUITE-GPL-3.0.txt).

`3-corax+.ch8` is Timendus' adaptation of corax89's opcode test. Its upstream
source is MIT-licensed; the MIT text is retained at
[`LICENSES/CORAX89-MIT.txt`](LICENSES/CORAX89-MIT.txt), while the adapted ROM
is distributed as part of the GPL-3.0 Timendus suite.

`2-ibm-logo.ch8` is an unattributed classic IBM-logo ROM reimplemented by
Timendus. Timendus says the original author is unknown. The file is distributed
through the GPL-3.0-licensed suite; no stronger attribution is available for
the original program.

The repository's public redistributable copies are also summarized in
[`../THIRD_PARTY_NOTICES.md`](../THIRD_PARTY_NOTICES.md).

### SHA-256 hashes at acquisition

| File | Size (bytes) | SHA-256 |
|---|---|---|
| `1-chip8-logo.ch8` | 260 | `37826618d9053d934cc623eeb005d0d73b66f2c619ebef6e25ed3ac62de8140a` |
| `2-ibm-logo.ch8` | 132 | `053cf3da488369c2b5943abacced3b9c34a48db192ffefeea4cc0bd51e96c4bf` |
| `3-corax+.ch8` | 997 | `e6f5cf81effc785f9e1dc85f398094269b2f85ad6abeee0b3c32fb4503086482` |
| `4-flags.ch8` | 1055 | `f7a020d703434f7bbc56bf39854d9e344b0de48cbda5b221a487c5b4479b7c5f` |
| `6-keypad.ch8` | 913 | `1a5c9be7ac738cfbd25a5c38ff8fe21be7b1d1762c86884dbe50eba83ab29617` |

All files were verified to load via `Machine.load_rom` without
`RomError` at acquisition, and each recorded hash was re-verified against
the upstream `bin/` file on 2026-12-16.

### Not acquired in this phase

The remaining suite ROMs are intentionally not vendored (design decision 11):
`5-quirks.ch8` is excluded from the v1 bar (quirks out of scope), `7-beep.ch8`
is skipped (sound deferred), and `8-scrolling.ch8` is not baseline CHIP-8.

## Gameplay ROMs

### Source and provenance

The gameplay ROMs were acquired on 2026-12-16 from the
[kripod/chip8-roms](https://github.com/kripod/chip8-roms) repository
(`games/` directory, `master` branch), which mirrors the classic
**Revival Studios CHIP-8 pack**. The pack "can be freely distributed in its
original form"; each game belongs to its author, and per-game attribution is
preserved in the original filenames, which are kept unchanged here.

Raw download URLs:
`https://raw.githubusercontent.com/kripod/chip8-roms/master/games/<file>`

Every downloaded file was verified byte-for-byte against the upstream
repository's Git blob SHA-1 (`git hash-object`) at acquisition:

| File | Upstream Git blob SHA-1 |
|---|---|
| `Blitz [David Winter].ch8` | `0d2effabf28e06c6e89184c3313c95cede0fb211` |
| `Pong [Paul Vervalin, 1990].ch8` | `e371e91c0fc158fc82c81d15205404406f5446f0` |
| `Tetris [Fran Dachille, 1991].ch8` | `9f5e0874dbd03b5e99d32a1d81fe3cb343904cb4` |
| `Space Invaders [David Winter].ch8` | `3ada8dfe93a7d95925a9f52a1bf2cf385101bacd` |

### The five required titles (architecture decision record #8)

| File | Title | Author | Size (bytes) | SHA-256 |
|---|---|---|---|---|
| `2-ibm-logo.ch8` | IBM | Timendus suite (see above) | 132 | `053cf3da488369c2b5943abacced3b9c34a48db192ffefeea4cc0bd51e96c4bf` |
| `Blitz [David Winter].ch8` | Blitz | David Winter, 1996 | 391 | `e54d22df013a1db0681a7b587beafc574f3bdcb2b23f8563f81b7be9d58b37e0` |
| `Pong [Paul Vervalin, 1990].ch8` | Pong | Paul Vervalin, 1990 | 246 | `1db31d734b9352f96aa5e11d9a3085b043a04f21cc793ac9bfde62f857f983e9` |
| `Tetris [Fran Dachille, 1991].ch8` | Tetris | Fran Dachille, 1991 | 494 | `667cb026dee03f59f3a2fd81a2ffeab47da87731883f9601d37ba019976f94dd` |
| `Space Invaders [David Winter].ch8` | Space Invaders | David Winter, 1996 | 1301 | `00bb7001de52b562d98357d33375406c6d0308466d7d95c2580537d2451a75cd` |

The IBM title is the canonical IBM-logo ROM already bundled from the
Timendus suite: no separate "IBM" game exists in CHIP-8 collections, and the
IBM-logo program is the universally known "IBM" CHIP-8 ROM. Its hash and
provenance are recorded in the test-ROM table above.

### Strict Cowgod-profile review (design decision 11)

Each gameplay ROM was reviewed under the strict Cowgod core (unknown
opcodes are no-ops per core design decision 10; no quirks are enabled):

- Loads via `Machine.load_rom` without `RomError`.
- Ran 60 virtual seconds through the production execution path (`resume`
  plus `advance` at 60 fps with virtual timers active) without exceptions.
- Display output was inspected against expected reference behavior:
  - **IBM**: striped IBM logo, static (golden-hash regression already
    exists from Phase 1).
  - **Blitz**: title screen of enemy sprites; an Fx0A start wait; key
    input resumes execution and advances to a "LEVEL" intro screen.
    Gameplay itself depends on the sprite Y-wrap quirk: under an
    always-wrap baseline, obstacle sprites drawn past the bottom edge wrap
    onto the top edge and the aircraft collides immediately ("GAME OVER"
    within seconds), so the core clips the bottom edge by default and the
    quirk is a settings toggle (main-window revision D13). The original
    review verified Blitz only up to the intro screen — the gap manual
    acceptance exposed; the gameplay regression now lives in
    `tests/test_bundled_roms.py` (task 7.4).
  - **Pong**: ball animates between the side paddles.
  - **Tetris**: walled well with a falling tetromino; animates.
  - **Space Invaders**: marching invader rows, bunkers, and ground line;
    animates.
- Final manual playability on WSLg remains product-owner acceptance work
  (change `main-window`, task 6.2), not a test hash alone.

### Optional extras (task 3.4)

Three additional games from the same source were reviewed against the strict
Cowgod profile and provenance requirements (D11). All three pass:

| File | Title | Author | Size (bytes) | SHA-256 | Database platforms | Review outcome |
|---|---|---|---|---|---|---|
| `Lunar Lander (Udo Pernisz, 1979).ch8` | Lunar Lander | Udo Pernisz, 1979 | 1792 | `032c98610269d091f303e2eb06683912d880d151d2d5d0c3b14a65027cfc2fc5` | `originalChip8` | Animates after key 1; shows fuel gauge, altitude, descending lander |
| `Wall [David Winter].ch8` | Wall | David Winter, 1997 | 229 | `c0a5c1b3280cef3256f0e0445f288a66eb417029087ea1db37b015d517582f3c` | `originalChip8, modernChip8` | Responds to key input; 10 unique display states over 10 cycles (ball moves) |
| `Slide [Joyce Weisbecker].ch8` | Slide | Joyce Weisbecker | 388 | `716f5b65c34152af814f2d012199a09644522605bbd5cc03764741a73038eb73` | `originalChip8` | Animates after key 0; shows sliding puzzle grid |

**Syzygy [Roy Trevino, 1990].ch8** was reviewed and **excluded**: the
chip-8-database lists it as `chip48` platform only (quirk-dependent), and the
strict Cowgod review showed only a static border with no game content or
animation. Per D11, quirk-dependent candidates are excluded rather than
accommodated.

All extras were acquired on 2026-12-16 from the same kripod/chip8-roms source
and verified byte-for-byte against the upstream Git blob SHA-1 and the
chip-8-database SHA-1 catalog.

### License and attribution (gameplay ROMs)

The Revival Studios CHIP-8 pack is freely distributable in its original
form. This project makes the seven bundled game ROMs available online in that
unchanged form, with original filenames and byte content preserved. The exact
upstream notice is retained at
[`LICENSES/REVIVAL-STUDIOS.txt`](LICENSES/REVIVAL-STUDIOS.txt); the broader
redistribution summary is in
[`../THIRD_PARTY_NOTICES.md`](../THIRD_PARTY_NOTICES.md).

Each game remains associated with its original author: Blitz and Space Invaders
belong to David Winter; Pong to Paul Vervalin; Tetris to Fran Dachille; Lunar
Lander to Udo Pernisz; Wall to David Winter; and Slide to Joyce Weisbecker.
