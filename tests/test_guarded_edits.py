"""Tests for guarded edits (task 3.2).

Spec `debug-control`: "Edits only while paused" scenarios — "Register edit
while paused", "Edit while running is rejected", "Out-of-range edit is
rejected", and "Program counter edit redirects execution". Design decisions
refer to `openspec/changes/timing-speed/design.md` (D8): each edit checks the
paused guard first (DebugError while RUNNING), then validates ranges
(ValueError), state unchanged on any error; PC edits cancel an active Fx0A
wait; interpreter-area memory is editable. Edit scope was confirmed by the
product owner during planning: V0-VF, I, PC, DT, ST, RAM.
"""

import pytest

from chip8.core.debug import BlockedReason, DebugError
from chip8.core.machine import Machine

PROGRAM = bytes([0x60, 0x00])  # 6xkk filler at 0x200


def _paused_machine(program: bytes = PROGRAM) -> Machine:
    """A machine with `program` loaded (fresh machines start PAUSED)."""
    machine = Machine()
    machine.load_rom(program)
    return machine


def test_register_edit_while_paused() -> None:
    """V5 set to 0x7F while paused reads back 0x7F (spec scenario)."""
    machine = _paused_machine()
    machine.set_register(5, 0x7F)
    assert machine.v_registers[5] == 0x7F


def test_all_edit_targets_work_while_paused() -> None:
    """V0-VF, I, PC, both timers, and any RAM byte are editable while paused."""
    machine = _paused_machine()
    machine.set_register(0, 0xAB)
    machine.set_index(0x1234)
    machine.set_pc(0x300)
    machine.set_delay_timer(42)
    machine.set_sound_timer(7)
    machine.set_memory(0xFFF, 0xCD)
    assert machine.v_registers[0] == 0xAB
    assert machine.i == 0x1234
    assert machine.pc == 0x300
    assert machine.delay_timer == 42
    assert machine.sound_timer == 7
    assert machine.memory_read(0xFFF) == 0xCD


def test_interpreter_area_memory_is_editable() -> None:
    """Memory edits may target the interpreter area (D8; keypad 0x1FF selector)."""
    machine = _paused_machine()
    machine.set_memory(0x1FF, 2)
    assert machine.memory_read(0x1FF) == 2


def test_edit_while_running_is_rejected() -> None:
    """Every edit raises DebugError while running; the state is unchanged."""
    machine = _paused_machine()
    machine.resume()
    registers_before = machine.v_registers
    edits = (
        lambda: machine.set_register(0, 1),
        lambda: machine.set_index(1),
        lambda: machine.set_pc(0x300),
        lambda: machine.set_delay_timer(1),
        lambda: machine.set_sound_timer(1),
        lambda: machine.set_memory(0x300, 1),
    )
    for edit in edits:
        with pytest.raises(DebugError):
            edit()
    assert machine.v_registers == registers_before
    assert machine.pc == 0x200
    assert machine.i == 0
    assert machine.delay_timer == 0
    assert machine.sound_timer == 0
    assert machine.memory_read(0x300) == 0


def test_guard_is_checked_before_range_validation() -> None:
    """While RUNNING the DebugError guard wins over range errors (D8 ordering)."""
    machine = _paused_machine()
    machine.resume()
    with pytest.raises(DebugError):
        machine.set_register(0, 256)  # out of range AND running: guard first
    with pytest.raises(DebugError):
        machine.set_memory(0x1000, 1)
    assert machine.v_registers[0] == 0


def test_out_of_range_edit_is_rejected() -> None:
    """V=256, PC=0x1000, and RAM beyond 0xFFF raise ValueError (spec scenario)."""
    machine = _paused_machine()
    with pytest.raises(ValueError):
        machine.set_register(0, 256)
    with pytest.raises(ValueError):
        machine.set_pc(0x1000)
    with pytest.raises(ValueError):
        machine.set_memory(0x1000, 1)
    assert machine.v_registers[0] == 0  # nothing applied
    assert machine.pc == 0x200
    assert machine.memory_read(0xFFF) == 0


@pytest.mark.parametrize("bad", [-1, 256, 0x100])
def test_8_bit_values_are_range_checked(bad: int) -> None:
    """Register, timer, and memory values outside 0-255 raise ValueError."""
    machine = _paused_machine()
    with pytest.raises(ValueError):
        machine.set_register(3, bad)
    with pytest.raises(ValueError):
        machine.set_delay_timer(bad)
    with pytest.raises(ValueError):
        machine.set_sound_timer(bad)
    with pytest.raises(ValueError):
        machine.set_memory(0x300, bad)
    assert machine.v_registers[3] == 0
    assert machine.delay_timer == 0
    assert machine.sound_timer == 0
    assert machine.memory_read(0x300) == 0


def test_register_index_is_range_checked() -> None:
    """V-register indices outside 0-15 raise ValueError."""
    machine = _paused_machine()
    with pytest.raises(ValueError):
        machine.set_register(16, 1)
    with pytest.raises(ValueError):
        machine.set_register(-1, 1)


def test_index_register_is_16_bit() -> None:
    """I is 16-bit for edits: 0x0000-0xFFFF valid, beyond raises ValueError."""
    machine = _paused_machine()
    with pytest.raises(ValueError):
        machine.set_index(0x10000)
    machine.set_index(0xFFFF)
    assert machine.i == 0xFFFF
    machine.set_index(0)
    assert machine.i == 0


def test_register_value_boundaries_are_valid() -> None:
    """0 and 255 are valid register values."""
    machine = _paused_machine()
    machine.set_register(0, 0)
    machine.set_register(1, 255)
    assert machine.v_registers[0] == 0
    assert machine.v_registers[1] == 255


def test_program_counter_edit_redirects_execution() -> None:
    """Stepping after a PC edit executes the instruction at the new address."""
    # 0x200: V0 = 0xAA; 0x202: V1 = 0xBB. Redirect PC to 0x202 and step.
    machine = _paused_machine(bytes([0x60, 0xAA, 0x61, 0xBB]))
    machine.set_pc(0x202)
    machine.step_one()
    assert machine.pc == 0x204
    assert machine.v_registers[1] == 0xBB  # the instruction at 0x202 executed
    assert machine.v_registers[0] == 0x00  # 0x200 was skipped


def test_pc_edit_cancels_an_active_fx0a_wait() -> None:
    """Editing the PC during an Fx0A wait cancels the wait (D8).

    Execution continues from the new PC instead of completing an instruction
    the user navigated away from.
    """
    machine = _paused_machine(bytes([0xF0, 0x0A, 0x60, 0x77]))  # Fx0A at 0x200
    machine.step_one()  # Fx0A executes: blocked, PC frozen at 0x200
    assert machine.blocked_reason is BlockedReason.WAITING_FOR_KEY
    machine.set_pc(0x202)
    assert machine.blocked_reason is BlockedReason.NONE  # wait cancelled
    machine.step_one()  # executes at the new PC, not completing the wait
    assert machine.pc == 0x204
    assert machine.v_registers[0] == 0x77
