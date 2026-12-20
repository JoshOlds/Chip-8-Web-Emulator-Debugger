"""Splash and IBM-logo smoke runs (task 5.2).

The two smoke ROMs run their documented cycle counts (39 and 20 per the suite
README) and rely on the instruction cap to stop their endless loops. The
display goldens were visually verified against the suite's published expected
results before freezing (design decision 12): the emulator output was compared
pixel-for-pixel against the suite screenshots `pictures/chip-8-logo.png` and
`pictures/ibm-logo.png` (decoded from the PNGs) with 0 mismatches over 2048
pixels each; the comparison evidence is recorded in `docs/project-status.md`.
"""

from rom_runner import display_hash, load_rom_file, run_capped

# (ROM file, documented cycle count, frozen display SHA-256 golden, on-pixel count)
SPLASH_GOLDEN = (
    "1-chip8-logo.ch8",
    39,
    "fb73a2421695e8d49a7d5c6b441b99ff7a9a99de409da9e767321c00e1b4541b",
    520,
)
IBM_GOLDEN = (
    "2-ibm-logo.ch8",
    20,
    "3b4e1991dcd518755b7d259bb7d508659e0b31577ba4eda6534990745cdf001a",
    230,
)


def _run_golden(golden: tuple[str, int, str, int]) -> tuple[str, int]:
    """Run a smoke ROM to its documented cycle count; return (hash, on-pixels)."""
    rom, cycles, _golden_hash, _on_pixels = golden
    machine = load_rom_file(rom)
    executed = run_capped(machine, cycles)
    assert executed == cycles
    return display_hash(machine), sum(machine.display)


def test_splash_smoke_run_matches_golden() -> None:
    """The splash ROM renders the suite's CHIP-8 title card at its 39-cycle mark."""
    digest, on_pixels = _run_golden(SPLASH_GOLDEN)
    assert digest == SPLASH_GOLDEN[2]
    assert on_pixels == SPLASH_GOLDEN[3]


def test_ibm_smoke_run_matches_golden() -> None:
    """The IBM ROM renders the classic IBM logo at its 20-cycle mark."""
    digest, on_pixels = _run_golden(IBM_GOLDEN)
    assert digest == IBM_GOLDEN[2]
    assert on_pixels == IBM_GOLDEN[3]
