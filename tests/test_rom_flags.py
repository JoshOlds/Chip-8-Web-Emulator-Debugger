"""Flags test conformance run (task 5.4; clocked regression task 4.2).

The flags test checks math opcodes (8xy1-8xyE) and Fx1E for correct output
values, correct vF flags, and correct behavior when vF is used as the vX or
vY operand — the exact cases the flag-write-last ordering must satisfy. The
run reaches a stable final screen (verified stable at 1957, 5000, and 20000
instructions). The golden was verified against the suite's documented expected
result before freezing (design decision 12): the output matches the suite
screenshot `pictures/flags.png` pixel-for-pixel (0 mismatches over 2048
pixels), and a full-display scan finds zero cross markers; the evidence is
recorded in `docs/project-status.md`.

Phase 2 re-runs the same golden under the clocked runner at default speed
(timing-speed design decision 11): the existing frozen hash must match
exactly; no new golden is minted.
"""

from rom_runner import (
    DEFAULT_MAX_FRAMES,
    display_hash,
    load_rom_file,
    run_clocked,
    run_until_stable,
)

# (ROM file, frozen display SHA-256 golden, on-pixel count)
FLAGS_GOLDEN = (
    "4-flags.ch8",
    "d7e097532dd8129c83403c93d1f65f80cfa1a4c41d2bddc8973bbeb9115f62c9",
    495,
)


def test_flags_conformance_matches_golden() -> None:
    """The flags test reaches its stable all-pass screen; display matches the golden."""
    rom, golden_hash, on_pixels = FLAGS_GOLDEN
    machine = load_rom_file(rom)
    run_until_stable(machine)  # defaults: 100k instruction cap, 1k stable window
    assert display_hash(machine) == golden_hash
    assert sum(machine.display) == on_pixels


def test_flags_conformance_matches_golden_under_clock() -> None:
    """The flags test reproduces the frozen golden under the clocked runner (4.2).

    Default speed, fixed 1/60 s frames, no new golden.
    """
    rom, golden_hash, on_pixels = FLAGS_GOLDEN
    machine = load_rom_file(rom)
    frames = run_clocked(machine)
    assert frames < DEFAULT_MAX_FRAMES  # converged, not capped
    assert display_hash(machine) == golden_hash
    assert sum(machine.display) == on_pixels
