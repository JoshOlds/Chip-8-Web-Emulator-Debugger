"""Unit tests for the machine-state skeleton (task 1.1).

Spec `core-emulation`: "Machine state and lifecycle" (initial state) and
"Font set" (font placement and data). The expected font bytes below are an
independent transcription of the Cowgod §2.4 listing, deliberately not
imported from `chip8.core.machine`, so the byte-for-byte comparison is not
circular.
"""

import random

import pytest

from chip8.core.machine import (
    DEFAULT_RNG_SEED,
    DISPLAY_HEIGHT,
    DISPLAY_WIDTH,
    FONT_ADDRESS,
    KEY_COUNT,
    RAM_SIZE,
    STACK_SIZE,
    Machine,
)

# Independent transcription of the Cowgod §2.4 font: sixteen glyphs, five
# bytes each.
EXPECTED_FONT = bytes.fromhex(
    "F0 90 90 90 F0"  # 0
    "20 60 A0 20 20"  # 1
    "F0 10 F0 80 F0"  # 2
    "F0 10 F0 10 F0"  # 3
    "90 90 F0 10 10"  # 4
    "F0 80 F0 10 F0"  # 5
    "F0 80 F0 90 F0"  # 6
    "F0 10 20 40 40"  # 7
    "F0 90 F0 90 F0"  # 8
    "F0 90 F0 10 F0"  # 9
    "F0 90 F0 90 90"  # A
    "E0 90 E0 90 E0"  # B
    "F0 80 80 80 F0"  # C
    "E0 90 90 90 E0"  # D
    "F0 80 F0 80 F0"  # E
    "F0 80 F0 80 80"  # F
)


def test_fresh_machine_state_is_cleared() -> None:
    """A fresh machine starts cleared, with the font in the interpreter area."""
    machine = Machine()
    assert machine.v_registers == (0,) * 16
    assert machine.i == 0
    assert machine.pc == 0
    assert machine.sp == 0
    assert machine.stack == (0,) * STACK_SIZE
    assert machine.delay_timer == 0
    assert machine.sound_timer == 0
    assert machine.keys == (False,) * KEY_COUNT
    assert machine.display == bytes(DISPLAY_WIDTH * DISPLAY_HEIGHT)
    # RAM is zero everywhere except the font region.
    assert machine.memory_range(0x000, FONT_ADDRESS) == bytes(FONT_ADDRESS)
    tail = RAM_SIZE - FONT_ADDRESS - len(EXPECTED_FONT)
    assert machine.memory_range(FONT_ADDRESS + len(EXPECTED_FONT), tail) == bytes(tail)


def test_font_matches_cowgod_listing_byte_for_byte() -> None:
    """The loaded font matches the Cowgod §2.4 listing byte-for-byte."""
    machine = Machine()
    assert len(EXPECTED_FONT) == 80
    assert machine.memory_range(FONT_ADDRESS, len(EXPECTED_FONT)) == EXPECTED_FONT
    # Spec example: the "0" glyph is F0 90 90 90 F0 at the font base.
    assert machine.memory_range(FONT_ADDRESS, 5) == bytes([0xF0, 0x90, 0x90, 0x90, 0xF0])
    # Glyphs are five bytes apart: "1" starts at FONT_ADDRESS + 5.
    assert machine.memory_range(FONT_ADDRESS + 5, 5) == bytes([0x20, 0x60, 0xA0, 0x20, 0x20])


def test_accessors_reflect_state_changes() -> None:
    """Accessors report the machine's current state.

    Skeleton-phase wiring check: state is poked directly because execution
    and key commands arrive in later tasks; those tasks re-verify the same
    accessors through public state changes.
    """
    machine = Machine()
    machine._v_registers[3] = 0xAB
    machine._i = 0x123
    machine._pc = 0x204
    machine._stack[1] = 0x2FF
    machine._sp = 2
    machine._delay_timer = 42
    machine._sound_timer = 7
    machine._keys[0xC] = True
    machine._display[3 * DISPLAY_WIDTH + 5] = 1
    machine._ram[0x200] = 0xFF

    assert machine.v_registers[3] == 0xAB
    assert machine.i == 0x123
    assert machine.pc == 0x204
    assert machine.stack[1] == 0x2FF
    assert machine.sp == 2
    assert machine.delay_timer == 42
    assert machine.sound_timer == 7
    assert machine.keys[0xC] is True
    assert machine.display[3 * DISPLAY_WIDTH + 5] == 1
    assert machine.memory_read(0x200) == 0xFF


def test_accessors_return_snapshots_not_live_state() -> None:
    """Snapshot accessors return copies; later state changes don't rewrite them."""
    machine = Machine()
    registers_before = machine.v_registers
    display_before = machine.display
    keys_before = machine.keys
    machine._v_registers[0] = 9
    machine._display[0] = 1
    machine._keys[0] = True
    assert registers_before[0] == 0
    assert display_before[0] == 0
    assert keys_before[0] is False


def test_memory_read_and_range_within_bounds() -> None:
    """In-bounds reads return the expected RAM bytes, including the last byte."""
    machine = Machine()
    machine._ram[0xFFF] = 0x5A
    assert machine.memory_read(0xFFF) == 0x5A
    assert machine.memory_read(0x000) == 0x00
    assert machine.memory_range(0xFF0, 16) == bytes(15) + bytes([0x5A])
    assert machine.memory_range(0x000, 0) == b""


def test_memory_access_out_of_range_raises() -> None:
    """Out-of-range reads raise ValueError instead of wrapping or crashing."""
    machine = Machine()
    with pytest.raises(ValueError):
        machine.memory_read(-1)
    with pytest.raises(ValueError):
        machine.memory_read(RAM_SIZE)
    with pytest.raises(ValueError):
        machine.memory_range(0xFF0, 17)
    with pytest.raises(ValueError):
        machine.memory_range(0, -1)


def test_rng_default_seed_is_deterministic() -> None:
    """The machine RNG starts seeded with the fixed default seed."""
    machine = Machine()
    # First draw from a freshly seeded generator with the default seed.
    assert machine._rng.random() == random.Random(DEFAULT_RNG_SEED).random()


def test_set_rng_seed_makes_sequences_reproducible() -> None:
    """Identical seeds produce identical sequences; the seed survives clearing.

    Public determinism (Cxnn) is pinned in task 3.6; this checks the seam
    itself, including that clearing state re-seeds from the remembered seed.
    """
    first, second = Machine(), Machine()
    first.set_rng_seed(1234)
    second.set_rng_seed(1234)
    assert [first._rng.random() for _ in range(5)] == [second._rng.random() for _ in range(5)]
    # Clearing state re-seeds from the remembered seed, not the default.
    first._clear_state()
    third = Machine()
    third.set_rng_seed(1234)
    assert first._rng.random() == third._rng.random()
