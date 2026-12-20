"""Tests for index and memory opcodes (task 3.3).

Spec `core-emulation`: "Font set" (Fx29 glyph pointer) plus the behaviors
pinned by design decision 6: Fx1E is a plain 16-bit sum (unmasked), Fx33
BCD stores at masked addresses, Fx55/Fx65 copy V0..Vx blocks with masked
addresses and leave I unchanged. Register/index setup pokes state directly
to isolate the opcode under test (no public write seam until Phase 2).
"""

from chip8.core.machine import FONT_ADDRESS, Machine


def _machine_with(program: bytes) -> Machine:
    """A machine with `program` loaded at 0x200 and the PC ready to run."""
    machine = Machine()
    machine.load_rom(program)
    return machine


def test_annn_sets_index() -> None:
    """Annn loads nnn into I."""
    machine = _machine_with(bytes([0xA2, 0x34]))
    machine.step_one()
    assert machine.i == 0x234


def test_fx1e_is_a_plain_16_bit_sum() -> None:
    """Fx1E adds Vx to I without masking; overflow past 0xFFF is preserved."""
    machine = _machine_with(bytes([0xF1, 0x1E]))
    machine._i = 0xFF0
    machine._v_registers[1] = 0x20
    machine.step_one()
    assert machine.i == 0x1010  # 0xFF0 + 0x20, not masked to 12 bits


def test_fx29_points_at_each_glyph() -> None:
    """Fx29 sets I to font base + 5 * (Vx & 0xF) for all 16 digits."""
    for digit in range(16):
        machine = _machine_with(bytes([0xF1, 0x29]))
        machine._v_registers[1] = digit
        machine.step_one()
        assert machine.i == FONT_ADDRESS + 5 * digit


def test_fx29_uses_only_the_low_nibble() -> None:
    """Fx29 masks Vx to its low nibble: 0x1B selects glyph B."""
    machine = _machine_with(bytes([0xF1, 0x29]))
    machine._v_registers[1] = 0x1B
    machine.step_one()
    assert machine.i == FONT_ADDRESS + 5 * 0xB


def test_fx33_bcd_of_small_values() -> None:
    """Fx33 of 7 stores 0, 0, 7 at I, I+1, I+2."""
    machine = _machine_with(bytes([0xF4, 0x33]))
    machine._i = 0x300
    machine._v_registers[4] = 7
    machine.step_one()
    assert machine.memory_range(0x300, 3) == bytes((0, 0, 7))


def test_fx33_bcd_boundaries() -> None:
    """BCD of 0, 99, 100, and 255 decomposes correctly."""
    cases = ((0, (0, 0, 0)), (99, (0, 9, 9)), (100, (1, 0, 0)), (255, (2, 5, 5)))
    for value, expected in cases:
        machine = _machine_with(bytes([0xF2, 0x33]))
        machine._i = 0x400
        machine._v_registers[2] = value
        machine.step_one()
        assert machine.memory_range(0x400, 3) == bytes(expected)


def test_fx33_masks_addresses_near_ram_end() -> None:
    """Fx33 at I = 0xFFF wraps its stores into 0x000 and 0x001."""
    machine = _machine_with(bytes([0xF2, 0x33]))
    machine._i = 0xFFF
    machine._v_registers[2] = 223  # BCD: 2, 2, 3
    machine.step_one()
    assert machine.memory_read(0xFFF) == 2
    assert machine.memory_read(0x000) == 2
    assert machine.memory_read(0x001) == 3


def test_fx55_stores_block_without_incrementing_i() -> None:
    """Fx55 with x = 3 copies V0..V3 to RAM; I stays put."""
    machine = _machine_with(bytes([0xF3, 0x55]))
    machine._i = 0x300
    for index, value in enumerate((0xAA, 0xBB, 0xCC, 0xDD)):
        machine._v_registers[index] = value
    machine.step_one()
    assert machine.memory_range(0x300, 4) == bytes((0xAA, 0xBB, 0xCC, 0xDD))
    assert machine.i == 0x300


def test_fx55_with_x_zero_stores_only_v0() -> None:
    """Fx55 with x = 0 stores V0 only."""
    machine = _machine_with(bytes([0xF0, 0x55]))
    machine._i = 0x300
    machine._v_registers[0] = 0x42
    machine._v_registers[1] = 0x99  # must not be stored
    machine.step_one()
    assert machine.memory_range(0x300, 2) == bytes((0x42, 0x00))


def test_fx65_loads_block_without_incrementing_i() -> None:
    """Fx65 with x = 3 loads V0..V3 from RAM; I stays put."""
    machine = _machine_with(bytes([0xF3, 0x65]))
    machine._i = 0x300
    machine._ram[0x300:0x304] = bytes((0x11, 0x22, 0x33, 0x44))
    machine.step_one()
    assert machine.v_registers[0:4] == (0x11, 0x22, 0x33, 0x44)
    assert machine.i == 0x300


def test_fx65_with_x_zero_loads_only_v0() -> None:
    """Fx65 with x = 0 loads V0 only."""
    machine = _machine_with(bytes([0xF0, 0x65]))
    machine._i = 0x300
    machine._ram[0x300] = 0x77
    machine._ram[0x301] = 0x88  # must not be loaded
    machine.step_one()
    assert machine.v_registers[0] == 0x77
    assert machine.v_registers[1] == 0


def test_fx55_masks_addresses_near_ram_end() -> None:
    """Fx55 wraps past the end of RAM: the block tail lands at 0x000."""
    machine = _machine_with(bytes([0xF2, 0x55]))
    machine._i = 0xFFF
    machine._v_registers[0] = 0xDE
    machine._v_registers[1] = 0xAD
    machine._v_registers[2] = 0xBE
    machine.step_one()
    # x = 2 -> store V0..V2 at 0xFFF, 0x000, 0x001.
    assert machine.memory_read(0xFFF) == 0xDE
    assert machine.memory_read(0x000) == 0xAD
    assert machine.memory_read(0x001) == 0xBE


def test_fx_undefined_combinations_are_noops() -> None:
    """Fx00, Fx01, Fx08 are outside the standard set: nothing changes."""
    for kk in (0x00, 0x01, 0x08):
        machine = _machine_with(bytes([0xF1, kk]))
        machine._i = 0x300
        machine._v_registers[1] = 0x55
        machine.step_one()
        assert machine.i == 0x300
        assert machine.v_registers[1] == 0x55
        assert machine.pc == 0x202
