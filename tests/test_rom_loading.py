"""Tests for ROM loading and reset (task 2.2).

Spec `core-emulation`: "ROM loading and validation" (valid ROM loads at 0x200
with the interpreter area untouched; rejections leave machine state unchanged)
and "Machine state and lifecycle" (reset reloads the current ROM). Design
decision 7. Execution-based reset checks arrive with the executor (task 3.1);
state is poked here to pin the reset contract in this phase.
"""

import pytest

from chip8.core.machine import (
    DISPLAY_HEIGHT,
    DISPLAY_WIDTH,
    FONT,
    FONT_ADDRESS,
    RAM_SIZE,
    Machine,
)
from chip8.core.rom import ROM_LOAD_ADDRESS, ROM_MAX_SIZE, RomError

ROM = bytes([0x12, 0x34, 0x56, 0x78])


def _loaded_machine() -> Machine:
    """A machine with the standard test ROM loaded."""
    machine = Machine()
    machine.load_rom(ROM)
    return machine


def test_valid_rom_lands_at_load_address() -> None:
    """ROM bytes are copied to 0x200 and the PC starts there."""
    machine = _loaded_machine()
    assert machine.pc == ROM_LOAD_ADDRESS
    assert machine.memory_range(ROM_LOAD_ADDRESS, len(ROM)) == ROM
    assert machine.memory_range(ROM_LOAD_ADDRESS + len(ROM), 16) == bytes(16)


def test_interpreter_area_untouched_by_rom_load() -> None:
    """Loading never touches the interpreter area (font stays intact)."""
    machine = _loaded_machine()
    assert machine.memory_range(FONT_ADDRESS, len(FONT)) == FONT
    assert machine.memory_range(0x000, FONT_ADDRESS) == bytes(FONT_ADDRESS)


def test_maximum_size_rom_loads() -> None:
    """A ROM exactly filling the loadable region loads without error."""
    machine = Machine()
    machine.load_rom(bytes(ROM_MAX_SIZE))
    assert machine.pc == ROM_LOAD_ADDRESS
    assert machine.memory_range(ROM_LOAD_ADDRESS, ROM_MAX_SIZE) == bytes(ROM_MAX_SIZE)


def test_loading_replaces_current_rom() -> None:
    """A second load replaces the program and clears the old one's tail."""
    machine = Machine()
    machine.load_rom(ROM)
    machine.load_rom(b"\xff")
    assert machine.memory_range(ROM_LOAD_ADDRESS, 1) == b"\xff"
    assert machine.memory_range(ROM_LOAD_ADDRESS + 1, len(ROM) - 1) == bytes(len(ROM) - 1)


def test_invalid_rom_leaves_machine_unchanged() -> None:
    """Empty and oversized ROMs raise RomError with state untouched."""
    machine = _loaded_machine()
    ram_before = machine.memory_range(0x000, RAM_SIZE)
    pc_before = machine.pc
    for bad in (b"", bytes(ROM_MAX_SIZE + 1)):
        with pytest.raises(RomError):
            machine.load_rom(bad)
        assert machine.pc == pc_before
        assert machine.memory_range(0x000, RAM_SIZE) == ram_before


def test_rejected_load_installs_nothing() -> None:
    """A rejected first load leaves a fresh machine (no partial ROM)."""
    machine = Machine()
    with pytest.raises(RomError):
        machine.load_rom(bytes(ROM_MAX_SIZE + 1))
    assert machine.pc == 0
    assert machine.memory_range(ROM_LOAD_ADDRESS, 16) == bytes(16)


def test_reset_clears_state_and_reloads_current_rom() -> None:
    """Reset clears execution state and puts the ROM back at 0x200."""
    machine = _loaded_machine()
    # Poked state: execution arrives in task 3.1; this pins the reset contract.
    machine._pc = 0x300
    machine._v_registers[0] = 9
    machine._delay_timer = 42
    machine._sound_timer = 3
    machine._sp = 5
    machine._keys[1] = True
    machine._display[0] = 1

    machine.reset()

    assert machine.pc == ROM_LOAD_ADDRESS
    assert machine.memory_range(ROM_LOAD_ADDRESS, len(ROM)) == ROM
    assert machine.v_registers == (0,) * 16
    assert machine.delay_timer == 0
    assert machine.sound_timer == 0
    assert machine.sp == 0
    assert machine.keys[1] is False
    assert machine.display == bytes(DISPLAY_WIDTH * DISPLAY_HEIGHT)


def test_reset_without_rom_stays_cleared() -> None:
    """Reset with no ROM loaded leaves a cleared machine with the font."""
    machine = Machine()
    machine.reset()
    assert machine.pc == 0
    assert machine.memory_range(FONT_ADDRESS, len(FONT)) == FONT
    assert machine.display == bytes(DISPLAY_WIDTH * DISPLAY_HEIGHT)


def test_reset_preserves_rng_seed() -> None:
    """The RNG seed survives reset, so reset machines stay deterministic."""
    machine = Machine()
    machine.set_rng_seed(999)
    machine.reset()
    reference = Machine()
    reference.set_rng_seed(999)
    assert machine._rng.random() == reference._rng.random()
