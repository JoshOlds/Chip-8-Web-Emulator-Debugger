"""Tests for run/pause control and blocked-reason reporting (task 1.2).

Spec `debug-control`: "Run and pause state", "Blocked reason reporting"
(WAITING_FOR_KEY while running and while paused), and "Step-into: step while
running is rejected". Design decisions refer to
`openspec/changes/timing-speed/design.md`. The "further advances execute
nothing" half of the pause scenario is covered by `tests/test_timing_clock.py`
(task 2.2), which introduces `advance`.
"""

import pytest

from chip8.core.debug import BlockedReason, DebugError, ExecutionState
from chip8.core.machine import Machine


def _loaded_machine(program: bytes) -> Machine:
    """A machine with `program` loaded (fresh machines start PAUSED)."""
    machine = Machine()
    machine.load_rom(program)
    return machine


def test_fresh_machine_is_paused() -> None:
    """A newly created machine is PAUSED."""
    assert Machine().state is ExecutionState.PAUSED


def test_load_rom_starts_paused() -> None:
    """Loading a ROM leaves the machine PAUSED (timing-speed D4)."""
    machine = _loaded_machine(bytes([0x60, 0x42]))
    assert machine.state is ExecutionState.PAUSED


def test_resume_and_pause_are_idempotent() -> None:
    """Repeated resume/pause calls settle on the requested state."""
    machine = _loaded_machine(bytes([0x60, 0x42]))
    machine.resume()
    machine.resume()
    assert machine.state is ExecutionState.RUNNING
    machine.pause()
    machine.pause()
    assert machine.state is ExecutionState.PAUSED


def test_reset_keeps_execution_state() -> None:
    """Reset clears state and reloads the ROM but keeps RUNNING/PAUSED."""
    running = _loaded_machine(bytes([0x60, 0x42]))
    running.resume()
    running.reset()
    assert running.state is ExecutionState.RUNNING
    assert running.pc == 0x200  # state cleared, ROM reloaded

    paused = _loaded_machine(bytes([0x60, 0x42]))
    paused.step_one()
    paused.reset()
    assert paused.state is ExecutionState.PAUSED


def test_blocked_reason_is_none_when_not_blocked() -> None:
    """A machine that is neither halted nor waiting reports NONE."""
    machine = _loaded_machine(bytes([0x60, 0x42]))
    assert machine.blocked_reason is BlockedReason.NONE


def test_wait_for_key_is_reported_while_paused() -> None:
    """Fx0A blocking reports WAITING_FOR_KEY while the machine is paused."""
    machine = _loaded_machine(bytes([0xF0, 0x0A]))  # Fx0A at 0x200
    machine.step_one()  # blocks; PC frozen at the Fx0A instruction
    assert machine.blocked_reason is BlockedReason.WAITING_FOR_KEY
    assert machine.state is ExecutionState.PAUSED


def test_wait_for_key_is_reported_while_running() -> None:
    """Fx0A blocking reports WAITING_FOR_KEY while the machine runs (D4)."""
    machine = _loaded_machine(bytes([0xF0, 0x0A]))
    machine.step_one()
    machine.resume()
    assert machine.blocked_reason is BlockedReason.WAITING_FOR_KEY
    assert machine.state is ExecutionState.RUNNING


def test_step_keeps_state_paused() -> None:
    """Stepping one instruction leaves the machine PAUSED."""
    machine = _loaded_machine(bytes([0x60, 0x42]))  # 6xkk: V0 = 0x42
    machine.step_one()
    assert machine.state is ExecutionState.PAUSED
    assert machine.v_registers[0] == 0x42
    assert machine.pc == 0x202


def test_step_while_running_is_rejected() -> None:
    """Step on a running machine raises DebugError and executes nothing."""
    machine = _loaded_machine(bytes([0x60, 0x42]))
    machine.resume()
    with pytest.raises(DebugError):
        machine.step_one()
    assert machine.pc == 0x200  # no instruction executed
    assert machine.v_registers == tuple([0] * 16)
