"""Corax+ opcode conformance run (task 5.3; clocked regression task 4.2).

Corax+ exercises every standard opcode and draws a checkmark (`image-ok`) or
cross (`image-no`) beside each code. The run reaches a stable final screen
(verified stable at 1627, 5000, and 20000 instructions). The golden was
verified against the suite's documented expected result before freezing
(design decision 12): the output matches the suite screenshot
`pictures/corax+.png` pixel-for-pixel (0 mismatches over 2048 pixels), and all
25 marker positions show checkmarks with no crosses; the evidence is recorded
in `docs/project-status.md`.

Phase 2 re-runs the same golden under the clocked runner at default speed
(timing-speed design decision 11). This is the regression that proves the
tick-before-instruction tie order does not disturb Corax+'s delay-timer check:
the DT checkmark is one of the 25 all-pass markers in the golden, so an exact
hash match confirms it survived the clocked scheduling.
"""

from rom_runner import (
    DEFAULT_MAX_FRAMES,
    display_hash,
    load_rom_file,
    run_clocked,
    run_until_stable,
)

# (ROM file, frozen display SHA-256 golden, on-pixel count)
CORAX_GOLDEN = (
    "3-corax+.ch8",
    "3a169977732592b4c48214c0459177b88779f822c18a722ab3465f4015831048",
    563,
)


def test_corax_conformance_matches_golden() -> None:
    """Corax+ reaches its stable all-pass screen; the display matches the golden."""
    rom, golden_hash, on_pixels = CORAX_GOLDEN
    machine = load_rom_file(rom)
    run_until_stable(machine)  # defaults: 100k instruction cap, 1k stable window
    assert display_hash(machine) == golden_hash
    assert sum(machine.display) == on_pixels


def test_corax_conformance_matches_golden_under_clock() -> None:
    """Corax+ reproduces the frozen golden under the clocked runner (task 4.2).

    Default speed, fixed 1/60 s frames, no new golden: the existing frozen
    hash must match exactly, including the delay-timer (DT) checkmark among
    the 25 all-pass markers.
    """
    rom, golden_hash, on_pixels = CORAX_GOLDEN
    machine = load_rom_file(rom)
    frames = run_clocked(machine)
    assert frames < DEFAULT_MAX_FRAMES  # converged, not capped
    assert display_hash(machine) == golden_hash
    assert sum(machine.display) == on_pixels
