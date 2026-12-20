"""Tests for breakpoints (task 3.1).

Spec `debug-control`: "Breakpoints", "Step-into: step over a breakpoint
address", and "Halts end the current advance". Design decisions refer to
`openspec/changes/timing-speed/design.md` (D5, D7).
"""

import pytest

from chip8.core.debug import BlockedReason, ExecutionState
from chip8.core.machine import Machine

# 32 filler instructions at 0x200-0x23F, then V0 = 0x77 at 0x240. A
# breakpoint at 0x240 is hit at instruction slot 33, partway through a
# 0.1 s advance (70 slots due).
PROGRAM = bytes([0x60, 0x00]) * 32 + bytes([0x60, 0x77])
BREAKPOINT_ADDRESS = 0x240


def _machine(program: bytes = PROGRAM) -> Machine:
    """A machine with `program` loaded (fresh machines start PAUSED)."""
    machine = Machine()
    machine.load_rom(program)
    return machine


def test_halt_before_the_breakpoint_instruction() -> None:
    """A running machine halts before executing the instruction at a breakpoint."""
    machine = _machine()
    machine.add_breakpoint(BREAKPOINT_ADDRESS)
    machine.resume()
    executed = machine.advance(0.1)
    assert machine.state is ExecutionState.PAUSED
    assert machine.blocked_reason is BlockedReason.BREAKPOINT
    assert machine.pc == BREAKPOINT_ADDRESS
    assert executed == 32  # the instruction at the breakpoint did not execute
    assert machine.v_registers[0] == 0x00  # filler value, not 0x77


def test_resume_continues_past_the_breakpoint() -> None:
    """Resuming executes the halted instruction once, then continues (D5)."""
    machine = _machine()
    machine.add_breakpoint(BREAKPOINT_ADDRESS)
    machine.resume()
    machine.advance(0.1)  # halts at 0x240
    machine.resume()
    assert machine.blocked_reason is BlockedReason.NONE
    # From the halt point, slot 33 becomes due after ~1.43 ms of fresh
    # virtual time; the exemption lets it execute without re-halting.
    assert machine.advance(0.0015) == 1
    assert machine.pc == BREAKPOINT_ADDRESS + 2
    assert machine.v_registers[0] == 0x77  # the breakpoint instruction ran
    assert machine.state is ExecutionState.RUNNING


def test_breakpoints_survive_reset_and_rom_load() -> None:
    """Breakpoints are debug configuration, not machine state (architecture §8)."""
    machine = _machine()
    machine.add_breakpoint(0x300)
    machine.reset()
    assert machine.breakpoints == frozenset({0x300})
    machine.load_rom(bytes([0x60, 0x42]))
    assert machine.breakpoints == frozenset({0x300})


def test_add_and_remove_are_set_semantics() -> None:
    """Duplicate adds and absent removes are no-ops."""
    machine = _machine()
    machine.add_breakpoint(0x300)
    machine.add_breakpoint(0x300)
    assert machine.breakpoints == frozenset({0x300})
    machine.remove_breakpoint(0x300)
    machine.remove_breakpoint(0x300)  # absent: no-op
    assert machine.breakpoints == frozenset()


@pytest.mark.parametrize("bad", [-1, 0x1000, 0x2000])
def test_breakpoint_addresses_are_range_checked(bad: int) -> None:
    """Addresses outside 0x000-0xFFF raise ValueError; nothing changes."""
    machine = _machine()
    with pytest.raises(ValueError):
        machine.add_breakpoint(bad)
    with pytest.raises(ValueError):
        machine.remove_breakpoint(bad)
    assert machine.breakpoints == frozenset()


def test_halts_end_the_current_advance() -> None:
    """After a halt, timers reflect only the time before the halt (D7)."""
    machine = _machine()
    machine._delay_timer = 1000
    machine.add_breakpoint(BREAKPOINT_ADDRESS)
    machine.resume()
    machine.advance(0.1)  # would run 70 instructions and 6 ticks if unchecked
    assert machine.pc == BREAKPOINT_ADDRESS
    assert machine.delay_timer == 998  # only the 2 ticks before the halt
    assert machine.state is ExecutionState.PAUSED


def test_step_over_a_breakpoint_address_executes() -> None:
    """Step never checks breakpoints: the user asked for that instruction (D5)."""
    # Stepping at a breakpoint address simply executes it.
    machine = _machine()
    machine.add_breakpoint(0x200)
    machine.step_one()
    assert machine.pc == 0x202
    assert machine.blocked_reason is BlockedReason.NONE

    # Stepping out of a BREAKPOINT halt clears the reason and executes.
    halted = _machine()
    halted.add_breakpoint(0x202)
    halted.resume()
    halted.advance(0.01)  # halts at 0x202 (resumed at 0x200, no exemption)
    assert halted.blocked_reason is BlockedReason.BREAKPOINT
    halted.step_one()
    assert halted.blocked_reason is BlockedReason.NONE
    assert halted.pc == 0x204
    assert halted.v_registers[0] == 0x00


def test_breakpoint_in_a_loop_re_hits_after_resume() -> None:
    """A breakpoint reached again later halts normally (no permanent exemption).

    0x200: V0 = 1 (filler); 0x202: JP 0x202 (jump to itself), watched by a
    breakpoint. Resuming at 0x202 executes the jump once via the exemption;
    the loop returns to 0x202 and the next slot halts again.
    """
    machine = _machine(bytes([0x60, 0x01, 0x12, 0x02]))
    machine.add_breakpoint(0x202)
    machine.resume()
    machine.advance(0.01)  # slot 1 runs; slot 2 halts at the breakpoint
    assert machine.pc == 0x202
    machine.resume()  # exemption now covers 0x202
    assert machine.advance(0.002) == 1  # the jump executes once
    assert machine.state is ExecutionState.RUNNING
    assert machine.pc == 0x202
    assert machine.advance(0.002) == 0  # the loop returns: halt again
    assert machine.state is ExecutionState.PAUSED
    assert machine.blocked_reason is BlockedReason.BREAKPOINT


def test_resume_while_fx0a_blocked_halts_at_the_following_breakpoint() -> None:
    """The exemption keys off the resumed-at PC (D5's rejected alternative).

    A one-shot "skip next check" flag would misfire here: resuming while
    Fx0A is blocked must not exempt the instruction after Fx0A. With the
    PC-equality exemption, the breakpoint at 0x202 halts correctly.
    """
    machine = _machine(bytes([0xF0, 0x0A, 0x60, 0x77]))  # Fx0A at 0x200
    machine.step_one()  # execute Fx0A: blocked, PC frozen at 0x200
    machine.add_breakpoint(0x202)
    machine.resume()  # resumes while blocked; the resumed-at PC is 0x200
    machine.press_key(1)
    machine.release_key(1)  # Fx0A completes: V0 = 1, PC = 0x202
    assert machine.pc == 0x202
    machine.advance(0.005)
    assert machine.state is ExecutionState.PAUSED
    assert machine.blocked_reason is BlockedReason.BREAKPOINT
    assert machine.pc == 0x202  # the instruction at 0x202 did not execute
    assert machine.v_registers[0] == 1  # the captured key, not 0x77
