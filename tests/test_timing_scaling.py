"""Tests for Fx0A under the clock and uniform speed scaling (task 2.3).

Spec `execution-timing`: "Timers keep running while waiting for a key" and
"Uniform speed scaling" scenarios — the automated form of acceptance
criterion §7.4 (speed scales CPU and timers together without desync). Design
decisions refer to `openspec/changes/timing-speed/design.md` (D7).
"""

from chip8.core.debug import BlockedReason, ExecutionState
from chip8.core.machine import BASE_RATE_HZ, TIMER_RATE_HZ, Machine

# V0 = 60, Fx15 (delay = 60), Fx0A at 0x204, then no-op filler so execution
# can continue after the wait completes.
FX0A_PROGRAM = bytes([0x60, 0x3C, 0xF0, 0x15, 0xF0, 0x0A]) + bytes([0x00, 0x00]) * 8


def _running_machine(program: bytes) -> Machine:
    """A machine with `program` loaded and RUNNING."""
    machine = Machine()
    machine.load_rom(program)
    machine.resume()
    return machine


def test_delay_timer_counts_down_during_fx0a() -> None:
    """Fx0A blocks the CPU while the delay timer keeps ticking (D7).

    Delay 60 over 0.5 virtual seconds blocked on Fx0A: PC frozen at the
    Fx0A instruction, delay timer reads 30, machine still RUNNING.
    """
    machine = _running_machine(FX0A_PROGRAM)
    for _ in range(5):
        machine.advance(0.1)  # 0.5 virtual seconds, blocked the whole time
    assert machine.pc == 0x204  # frozen at the Fx0A instruction
    assert machine.delay_timer == 30  # 60 - 30 ticks
    assert machine.blocked_reason is BlockedReason.WAITING_FOR_KEY
    assert machine.state is ExecutionState.RUNNING


def test_no_burst_after_the_key_wait_ends() -> None:
    """Blocked time is not banked: only 0.01 s executes after release (D7).

    The machine is blocked on Fx0A for 1 virtual second (700 slots consumed
    without executing); after the key press/release the next advance runs
    only 0.01 s worth of instructions, not a catch-up burst.
    """
    machine = _running_machine(FX0A_PROGRAM)
    for _ in range(10):
        machine.advance(0.1)  # blocked for 1 virtual second
    assert machine.blocked_reason is BlockedReason.WAITING_FOR_KEY
    machine.press_key(1)
    machine.release_key(1)
    assert machine.blocked_reason is BlockedReason.NONE
    assert machine.v_registers[0] == 1  # the captured key, stored in Vx of Fx0A
    assert machine.advance(0.01) == 7  # 0.01 s x 700 Hz, not 707
    assert machine.pc == 0x214  # 0x206 plus 7 instructions of filler


def test_cpu_and_timers_scale_together() -> None:
    """Speeds 0.5/1.0/10.0 scale counts proportionally at a constant ratio."""
    counts = {}
    for speed in (0.5, 1.0, 10.0):
        machine = _running_machine(bytes([0x60, 0x42]))
        machine.set_speed(speed)
        machine._delay_timer = 10_000  # high enough that every tick decrements
        executed = machine.advance(0.1)
        ticks = 10_000 - machine.delay_timer
        counts[speed] = (executed, ticks)
    assert counts[0.5] == (35, 3)
    assert counts[1.0] == (70, 6)
    assert counts[10.0] == (700, 60)
    # The tick-to-instruction ratio is invariant across all speeds: 60/R.
    for executed, ticks in counts.values():
        assert ticks * BASE_RATE_HZ == executed * TIMER_RATE_HZ


def test_speed_change_mid_run_keeps_the_clock_continuous() -> None:
    """Elapsed virtual time survives a speed change; the new rate applies after."""
    machine = _running_machine(bytes([0x60, 0x42]))
    machine._delay_timer = 1000
    first = machine.advance(0.05)  # speed 1.0: 0.05 virtual s
    machine.set_speed(2.0)
    second = machine.advance(0.05)  # adds 0.1 virtual s at the new rate
    assert first == 35
    assert second == 70  # not 35: the elapsed 0.05 s was preserved
    assert 1000 - machine.delay_timer == 9  # 3 + 6 ticks across the change
    assert machine.pc == 0x200 + 2 * 105
