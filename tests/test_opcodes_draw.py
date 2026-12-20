"""Tests for Dxyn draw semantics (task 3.4).

Spec `core-emulation`: "Draw and display semantics" (as modified by the
main-window revision) — XOR an n-byte sprite read from I (masked) onto the
display at (Vx, Vy); right-edge pixels always wrap, bottom-edge pixels wrap
only when the sprite Y-wrap quirk is enabled and are clipped by default;
VF = 1 iff the draw erased at least one pixel. Sprite data is written into
RAM at I directly (no public write seam until Phase 2).
"""

import pytest

from chip8.core.machine import DISPLAY_HEIGHT, DISPLAY_WIDTH, Machine


def _machine_with(program: bytes) -> Machine:
    """A machine with `program` loaded at 0x200 and the PC ready to run."""
    machine = Machine()
    machine.load_rom(program)
    return machine


def _pixel(machine: Machine, x: int, y: int) -> int:
    """Read one display pixel through the public accessor."""
    return machine.display[y * DISPLAY_WIDTH + x]


def test_draw_places_sprite_and_sets_vf_zero() -> None:
    """A sprite drawn on a blank display sets its pixels; VF = 0."""
    machine = _machine_with(bytes([0xD0, 0x11]))
    machine._i = 0x300
    machine._ram[0x300] = 0b10101010
    machine._v_registers[0] = 10
    machine._v_registers[1] = 12
    machine.step_one()
    for col in range(8):
        expected = (0b10101010 >> (7 - col)) & 1
        assert _pixel(machine, (10 + col) % DISPLAY_WIDTH, 12) == expected
    assert machine.v_registers[0xF] == 0


def test_draw_xor_toggles_existing_pixels() -> None:
    """Drawing the same sprite twice restores the blank display (XOR)."""
    machine = _machine_with(bytes([0xD0, 0x11, 0xD0, 0x11]))
    machine._i = 0x300
    machine._ram[0x300] = 0xFF
    machine._v_registers[0] = 0
    machine._v_registers[1] = 0
    machine.step_one()
    assert machine.v_registers[0xF] == 0
    machine.step_one()
    assert machine.display == bytes(DISPLAY_WIDTH * DISPLAY_HEIGHT)
    assert machine.v_registers[0xF] == 1  # the second draw erased every pixel


def test_draw_sets_vf_on_collision() -> None:
    """VF = 1 when the draw erases at least one pixel; XOR clears it."""
    machine = _machine_with(bytes([0xD0, 0x11]))
    machine._i = 0x300
    machine._ram[0x300] = 0b11000000  # bits 7 and 6 -> columns 0 and 1
    machine._v_registers[0] = 0
    machine._v_registers[1] = 0
    machine._display[0] = 1  # pre-set the pixel the sprite will erase
    machine.step_one()
    assert machine.v_registers[0xF] == 1
    assert _pixel(machine, 0, 0) == 0  # 1 XOR 1 = 0
    assert _pixel(machine, 1, 0) == 1  # 0 XOR 1 = 1


def test_draw_wraps_around_right_edge() -> None:
    """A sprite starting near the right edge wraps its overflow to the left."""
    machine = _machine_with(bytes([0xD0, 0x11]))
    machine._i = 0x300
    machine._ram[0x300] = 0b10000001  # leftmost and rightmost bits set
    machine._v_registers[0] = 60  # columns 60..67 -> 67 wraps to 3
    machine._v_registers[1] = 0
    machine.step_one()
    assert _pixel(machine, 60, 0) == 1  # bit 7 (leftmost pixel)
    assert _pixel(machine, 61, 0) == 0
    assert _pixel(machine, 3, 0) == 1  # bit 0 wrapped: 67 % 64 = 3


def test_draw_clips_bottom_edge_by_default() -> None:
    """Default profile clips sprite rows past the bottom edge (D13)."""
    machine = _machine_with(bytes([0xD0, 0x12]))  # Dx2: two sprite rows
    machine._i = 0x300
    machine._ram[0x300] = 0b00000001  # bit 0 -> rightmost column (7)
    machine._ram[0x301] = 0b01000000  # bit 6 -> column 1
    machine._v_registers[0] = 0
    machine._v_registers[1] = 31  # second row would land at y = 32
    machine.step_one()
    assert _pixel(machine, 7, 31) == 1  # first row drawn
    assert _pixel(machine, 1, 0) == 0  # second row clipped, not wrapped
    assert not any(machine.display[:DISPLAY_WIDTH])  # top edge untouched


def test_draw_wraps_bottom_edge_when_quirk_enabled() -> None:
    """Sprite rows wrap vertically past the bottom edge when enabled."""
    machine = _machine_with(bytes([0xD0, 0x12]))  # Dx2: two sprite rows
    machine._i = 0x300
    machine._ram[0x300] = 0b00000001  # bit 0 -> rightmost column (7)
    machine._ram[0x301] = 0b01000000  # bit 6 -> column 1
    machine._v_registers[0] = 0
    machine._v_registers[1] = 31  # second row lands at y = 32 % 32 = 0
    machine.set_sprite_wrap_y(True)
    machine.step_one()
    assert _pixel(machine, 7, 31) == 1
    assert _pixel(machine, 1, 0) == 1


def test_draw_wraps_around_both_edges_when_quirk_enabled() -> None:
    """A 2-row sprite at (63, 31) wraps horizontally and vertically."""
    machine = _machine_with(bytes([0xD0, 0x12]))
    machine._i = 0x300
    machine._ram[0x300] = 0b10000001  # row 0: bits 7 and 0
    machine._ram[0x301] = 0b01000000  # row 1: bit 6
    machine._v_registers[0] = 63
    machine._v_registers[1] = 31
    machine.set_sprite_wrap_y(True)
    machine.step_one()
    assert _pixel(machine, 63, 31) == 1  # row 0, bit 7
    assert _pixel(machine, 6, 31) == 1  # row 0, bit 0 wraps: 70 % 64 = 6
    assert _pixel(machine, 0, 0) == 1  # row 1 wraps to y=0; bit 6 -> x = 64 % 64 = 0


def test_wrap_quirk_is_configuration_and_validated() -> None:
    """The quirk is configuration (survives reset) and rejects non-bools."""
    machine = _machine_with(bytes([0xD0, 0x11]))
    machine.set_sprite_wrap_y(True)
    machine.reset()
    assert machine.sprite_wrap_y is True
    machine.load_rom(bytes([0xD0, 0x11]))
    assert machine.sprite_wrap_y is True
    with pytest.raises(TypeError):
        machine.set_sprite_wrap_y(1)


def test_sprite_is_read_from_masked_index() -> None:
    """Sprite bytes at I near the end of RAM wrap into 0x000."""
    machine = _machine_with(bytes([0xD0, 0x12]))
    machine._i = 0xFFF
    machine._ram[0xFFF] = 0b11111111
    machine._ram[0x000] = 0b00000000
    machine._v_registers[0] = 0
    machine._v_registers[1] = 0
    machine.step_one()
    assert _pixel(machine, 0, 0) == 1  # first sprite byte sits at 0xFFF
    assert _pixel(machine, 1, 0) == 1
    # The second sprite byte wraps to 0x000 (all zero): nothing on row 1.
    assert _pixel(machine, 0, 1) == 0


def test_draw_with_vx_as_vf_reads_coordinate_first() -> None:
    """Flags-test failure mode: Dx_ with x = F reads VF as the x coordinate first."""
    machine = _machine_with(bytes([0xDF, 0x11]))
    machine._i = 0x300
    machine._ram[0x300] = 0xFF
    machine._v_registers[0xF] = 8  # x coordinate comes from VF
    machine._v_registers[1] = 0
    machine.step_one()
    # Sprite drawn at x = 8..15 on a blank display: no erasure, VF = 0.
    assert _pixel(machine, 8, 0) == 1
    assert _pixel(machine, 15, 0) == 1
    assert machine.v_registers[0xF] == 0


def test_draw_multi_row_sprite() -> None:
    """An 8-row sprite (n = 8) draws every row."""
    machine = _machine_with(bytes([0xD0, 0x18]))
    machine._i = 0x300
    for row in range(8):
        machine._ram[0x300 + row] = 0b10000000 if row % 2 == 0 else 0b00000001
    machine._v_registers[0] = 4
    machine._v_registers[1] = 4
    machine.step_one()
    for row in range(8):
        column = 0 if row % 2 == 0 else 7
        assert _pixel(machine, 4 + column, 4 + row) == 1
    assert machine.v_registers[0xF] == 0
