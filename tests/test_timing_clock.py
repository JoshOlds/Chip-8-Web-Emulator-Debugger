"""Tests for the virtual machine clock (task 2.2).

Spec `execution-timing`: "Single virtual clock drives the machine", "CPU
executes at the base instruction rate", "Timers decrement at 60 Hz of virtual
time", "Elapsed-time clamp", and "Time does not pass while paused"; plus the
core-emulation delta scenario "Timers decrement under the clock". Design
decisions refer to `openspec/changes/timing-speed/design.md` (D1, D7, D10).

Each advance clamps real time to 0.1 s, so whole-virtual-second tests advance
in chunks of at most 0.1 s (which also exercises chunking invariance) or raise
the speed instead.
"""

import pytest

from chip8.core.debug import ExecutionState
from chip8.core.machine import BASE_RATE_HZ, Machine

# 6xkk: V0 = 0x42 — a simple non-blocking program; trailing zeros are 0000
# no-ops, so execution stays deterministic past the end of the ROM.
SIMPLE = bytes([0x60, 0x42])

# Fx15 sets the delay timer to 42 (decimal), Fx07 reads it straight back.
TIMER_ROUNDTRIP = bytes([0x60, 0x2A, 0xF0, 0x15, 0xF0, 0x07])


def _running_machine(program: bytes = SIMPLE) -> Machine:
    """A machine with `program` loaded and RUNNING."""
    machine = Machine()
    machine.load_rom(program)
    machine.resume()
    return machine


def test_virtual_time_scales_real_time_by_speed() -> None:
    """Speed 2.0 advanced by 0.05 s matches speed 1.0 advanced by 0.1 s."""
    fast = _running_machine()
    fast.set_speed(2.0)
    fast._delay_timer = 200
    fast.advance(0.05)
    slow = _running_machine()
    slow._delay_timer = 200
    slow.advance(0.1)
    assert fast.pc == slow.pc
    assert fast.v_registers == slow.v_registers
    assert fast.delay_timer == slow.delay_timer == 194  # 200 - 6 ticks


def test_cpu_executes_exactly_base_rate_in_one_virtual_second() -> None:
    """Ten 0.1 s advances at speed 1.0 execute exactly R instructions."""
    machine = _running_machine()
    executed = sum(machine.advance(0.1) for _ in range(10))
    assert executed == BASE_RATE_HZ


def test_chunking_does_not_change_the_result() -> None:
    """Two chunkings of 0.5 s total reach identical state.

    The clamp requirement forbids a single 0.5 s advance call (100 ms max per
    call), so "advanced once by 0.5 s" is one continuous run in 0.1 s chunks,
    compared against 50 x 0.01 s chunks.
    """
    one_run = _running_machine()
    one_run._delay_timer = 200
    single = sum(one_run.advance(0.1) for _ in range(5))
    chunked = _running_machine()
    chunked._delay_timer = 200
    many = sum(chunked.advance(0.01) for _ in range(50))
    assert single == many == 350
    assert one_run.pc == chunked.pc
    assert one_run.v_registers == chunked.v_registers
    assert one_run.delay_timer == chunked.delay_timer == 170  # 200 - 30 ticks


def test_delay_timer_decrements_exactly_60_times_per_second() -> None:
    """Delay 200 over 1 virtual second reads 140."""
    machine = _running_machine()
    machine._delay_timer = 200
    for _ in range(10):
        machine.advance(0.1)
    assert machine.delay_timer == 140


def test_timers_stop_at_zero_without_wrapping() -> None:
    """Sound timer 3 runs for 1 virtual second and reads 0, not wrapped."""
    machine = _running_machine()
    machine._sound_timer = 3
    for _ in range(10):
        machine.advance(0.1)
    assert machine.sound_timer == 0


def test_set_then_read_within_one_frame_reads_unchanged() -> None:
    """Fx15 sets 42 and Fx07 reads it back inside one 1/60 s interval."""
    machine = _running_machine(TIMER_ROUNDTRIP)
    machine.advance(0.005)  # 3 instructions; the first tick is not yet due
    assert machine.v_registers[0] == 42


def test_one_boundary_between_set_and_read_decrements_once() -> None:
    """Exactly one 60 Hz boundary between Fx15 and Fx07 reads 41.

    Slots: 1 = 6042, 2 = Fx15 (delay 42), 3-11 = 0000 no-ops, 12 = Fx07.
    Tick 1 is due at 1/60 s, between slot 11 (11/700 s) and slot 12
    (12/700 s), so Fx07 reads after exactly one decrement.
    """
    program = bytes([0x60, 0x2A, 0xF0, 0x15]) + bytes([0x00, 0x00]) * 9 + bytes([0xF0, 0x07])
    machine = _running_machine(program)
    machine.advance(0.02)  # slots 1-14 due; tick 1 due, tick 2 not
    assert machine.v_registers[0] == 41


def test_delay_timer_decrements_under_the_clock() -> None:
    """Core-emulation delta: delay 10 over 1/6 virtual second reads 0.

    Speed 2.0 with a 1/12 s advance is 1/6 virtual second = 10 ticks, and
    stays within the per-advance real-time clamp.
    """
    machine = _running_machine()
    machine.set_speed(2.0)
    machine._delay_timer = 10
    machine.advance(1 / 12)
    assert machine.delay_timer == 0


def test_long_stall_is_clamped() -> None:
    """A 5 s stall executes only 0.1 s of virtual time (clamp)."""
    machine = _running_machine()
    machine._delay_timer = 200
    executed = machine.advance(5.0)
    assert executed == 70  # 0.1 s x 700 Hz
    assert machine.delay_timer == 194  # 6 ticks, not 300


def test_negative_elapsed_time_rejected() -> None:
    """Negative real time raises ValueError and changes nothing."""
    machine = _running_machine()
    with pytest.raises(ValueError):
        machine.advance(-0.1)
    assert machine.pc == 0x200
    assert machine.advance(0.01) == 7  # the machine still runs normally


def test_paused_advance_is_a_noop() -> None:
    """A paused machine accumulates no time and executes nothing."""
    machine = Machine()
    machine.load_rom(SIMPLE)
    machine._delay_timer = 100
    assert machine.advance(1.0) == 0
    assert machine.pc == 0x200
    assert machine.delay_timer == 100
    assert machine.v_registers[0] == 0


def test_no_catch_up_after_resume() -> None:
    """Real time spent paused is not replayed on resume."""
    machine = _running_machine()
    first = machine.advance(0.01)
    machine.pause()
    for _ in range(5):
        assert machine.advance(0.1) == 0
    machine.resume()
    second = machine.advance(0.01)
    assert first == second == 7
    assert machine.pc == 0x200 + 2 * 14


def test_pause_discards_unprocessed_budget() -> None:
    """Pause truncates the clock: the unprocessed remainder is gone (D7).

    0.0101 s due 7 slots (last at 0.01 s); the 0.0001 s remainder is
    discarded, so after resume the next slot needs fresh virtual time.
    """
    machine = _running_machine()
    assert machine.advance(0.0101) == 7
    machine.pause()
    machine.resume()
    assert machine.advance(0.0007) == 0  # slot 8 not yet due from the stop point
    assert machine.advance(0.0008) == 1  # now due


def test_reset_zeroes_the_clock() -> None:
    """Reset restarts the clock so the tick phase is deterministic (D10)."""
    machine = _running_machine()
    machine.advance(0.05)  # consumes 3 ticks
    machine.reset()
    assert machine.pc == 0x200
    machine._delay_timer = 200
    assert machine.advance(0.05) == 35
    assert machine.delay_timer == 197  # 3 fresh ticks, not the stale phase


def test_load_rom_zeroes_the_clock() -> None:
    """ROM loading restarts the clock and starts PAUSED (D4, D10)."""
    machine = _running_machine()
    machine.advance(0.05)
    machine.load_rom(SIMPLE)
    assert machine.state is ExecutionState.PAUSED
    machine.resume()
    machine._delay_timer = 200
    assert machine.advance(0.05) == 35
    assert machine.delay_timer == 197
