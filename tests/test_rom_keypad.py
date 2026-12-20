"""Keypad conformance runs under the clock (tasks 4.4-4.5; design decision 12).

The suite's `6-keypad.ch8` selects its sub-test from the value at 0x1FF —
the suite's documented automation path: 1 = Ex9E key-down, 2 = ExA1
key-up, 3 = Fx0A get-key. Sub-tests 1 and 2 run with CHIP-8 keys 1 and 6
held from virtual time 0 (scripted input on the clocked runner); sub-test 3
presses, holds, and releases one key (task 4.5).

The frozen goldens were verified against the suite's published expected
results before freezing: the displays were compared visually (ASCII art vs
the suite screenshots `pictures/keypad-down.png` / `pictures/keypad-up.png` /
`pictures/keypad-getkey.png`, 12x-scale 768x384 PNGs) and pixel-for-pixel
(PNGs decoded and downsampled; 0 mismatches over 2048 pixels each). The Ex9E
run shows exactly keys 1 and 6 with the pressed graphic; the ExA1 run shows
every key except 1 and 6 with the pressed graphic; the Fx0A run shows the
checkmark and ALL GOOD with neither NOT HALTING nor NOT RELEASED — the
expected results recorded in
`openspec/changes/timing-speed/verification.md`.
"""

from rom_runner import (
    DEFAULT_MAX_FRAMES,
    display_hash,
    load_rom_file,
    run_clocked,
)

from chip8.core.machine import Machine

KEYPAD_ROM = "6-keypad.ch8"
HELD_KEYS = (1, 6)  # the suite's expected key state for sub-tests 1 and 2

# (sub-test value at 0x1FF, frozen display SHA-256 golden, on-pixel count)
DOWN_GOLDEN = (
    1,
    "7554e61f74fc93ba966cffb7d564b5675e046128ef6b0be26b3d50242032f268",
    187,
)
UP_GOLDEN = (
    2,
    "4315a6d4f252dd57e5084d15409c9dc3f1ad15c9332710ccf8b9060f8ef3639d",
    485,
)
GETKEY_GOLDEN = (
    3,
    "0f8016c455b8c768f369c9ebc6105d0eca926a50021d67afd3236cbd1ec0e625",
    60,
)

# Fx0A sub-test script: press key 1 at 0.25 s (frame 15, after Fx0A blocks at
# frame 11), hold six virtual frames, release at 0.35 s (frame 21).
GETKEY_SCRIPT = ((0.25, 1, "press"), (0.35, 1, "release"))


def _run_keypad_subtest(subtest: int, key_script=()) -> tuple[Machine, int]:
    """Select a sub-test via 0x1FF and run it under the clocked runner."""
    machine = load_rom_file(KEYPAD_ROM)
    machine.set_memory(0x1FF, subtest)  # guarded edit while PAUSED
    frames = run_clocked(machine, key_script=key_script)
    return machine, frames


def test_keypad_down_matches_golden() -> None:
    """Ex9E sub-test with keys 1 and 6 held matches the frozen golden (4.4)."""
    machine, frames = _run_keypad_subtest(
        DOWN_GOLDEN[0], tuple((0.0, key, "press") for key in HELD_KEYS)
    )
    assert frames < DEFAULT_MAX_FRAMES  # converged, not capped
    assert display_hash(machine) == DOWN_GOLDEN[1]
    assert sum(machine.display) == DOWN_GOLDEN[2]


def test_keypad_up_matches_golden() -> None:
    """ExA1 sub-test with keys 1 and 6 held matches the frozen golden (4.4)."""
    machine, frames = _run_keypad_subtest(
        UP_GOLDEN[0], tuple((0.0, key, "press") for key in HELD_KEYS)
    )
    assert frames < DEFAULT_MAX_FRAMES  # converged, not capped
    assert display_hash(machine) == UP_GOLDEN[1]
    assert sum(machine.display) == UP_GOLDEN[2]


def test_keypad_getkey_matches_golden() -> None:
    """Fx0A sub-test: press, hold, release; the ALL GOOD screen (task 4.5).

    The ROM sets the delay timer to 3 just before Fx0A and, after Fx0A
    returns, draws NOT HALTING if the timer is still non-zero and NOT
    RELEASED if the key is still held. The frozen golden shows the checkmark
    and ALL GOOD with neither error screen — re-verifying the Phase 1 Fx0A
    press-then-release semantics and the timers-tick-during-wait call.
    """
    machine, frames = _run_keypad_subtest(GETKEY_GOLDEN[0], GETKEY_SCRIPT)
    assert frames < DEFAULT_MAX_FRAMES  # converged, not capped
    assert display_hash(machine) == GETKEY_GOLDEN[1]
    assert sum(machine.display) == GETKEY_GOLDEN[2]
