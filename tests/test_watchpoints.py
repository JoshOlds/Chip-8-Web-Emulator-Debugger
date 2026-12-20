"""Tests for watchpoints (task 3.3).

Spec `debug-control`: "Watchpoints" and "Watchpoint baselines" scenarios,
plus the task's step report. Design decisions refer to
`openspec/changes/timing-speed/design.md` (D6, D7): per-instruction compare
against baselines in the run loop and `step_one`, plus after Fx0A completion
in `release_key`; a change pauses with WATCHPOINT and ends the advance;
baselines refresh silently on edits, reset, and ROM load; watchpoints
survive reset/ROM load; the hot path does no work when none exist.

Advance sizes are chosen so exactly N instruction slots become due:
slot k is due at k/700 s, so 0.002/0.003/0.005/0.006 s cover 1/2/3/4 slots.
"""

import pytest

from chip8.core.debug import BlockedReason, ExecutionState, WatchTarget
from chip8.core.machine import Machine


def _paused_machine(program: bytes) -> Machine:
    """A machine with `program` loaded (fresh machines start PAUSED)."""
    machine = Machine()
    machine.load_rom(program)
    return machine


def test_register_change_halts_after_the_instruction() -> None:
    """V3 watched; the instruction that changes V3 halts right after it."""
    machine = _paused_machine(bytes([0x63, 0x05]))  # V3 = 5 at 0x200
    v3_id = machine.add_watchpoint(WatchTarget.register(3))
    machine.resume()
    executed = machine.advance(0.002)  # exactly 1 slot due
    assert machine.state is ExecutionState.PAUSED
    assert machine.blocked_reason is BlockedReason.WATCHPOINT
    assert machine.triggered_watchpoints == (v3_id,)
    assert machine.pc == 0x202  # halted immediately after the instruction
    assert machine.v_registers[3] == 5  # the change was applied
    assert executed == 1


def test_memory_change_halts_via_fx55() -> None:
    """RAM watched; Fx55 writing a different value halts after the instruction."""
    # V0 = 1; V1 = 2; I = 0x300; Fx55 stores V0..V1 at I..I+1.
    machine = _paused_machine(bytes([0x60, 0x01, 0x61, 0x02, 0xA3, 0x00, 0xF1, 0x55]))
    ram_id = machine.add_watchpoint(WatchTarget.memory(0x300))
    machine.resume()
    executed = machine.advance(0.006)  # exactly 4 slots due
    assert machine.blocked_reason is BlockedReason.WATCHPOINT
    assert machine.triggered_watchpoints == (ram_id,)
    assert machine.memory_read(0x300) == 1
    assert machine.pc == 0x208
    assert executed == 4


def test_memory_change_halts_via_fx33() -> None:
    """RAM watched; Fx33 writing a different value halts after the instruction."""
    # V0 = 100; I = 0x300; Fx33 stores BCD 1,0,0 at I..I+2.
    machine = _paused_machine(bytes([0x60, 0x64, 0xA3, 0x00, 0xF0, 0x33]))
    ram_id = machine.add_watchpoint(WatchTarget.memory(0x300))
    machine.resume()
    executed = machine.advance(0.005)  # exactly 3 slots due
    assert machine.blocked_reason is BlockedReason.WATCHPOINT
    assert machine.triggered_watchpoints == (ram_id,)
    assert machine.memory_read(0x300) == 1  # the BCD hundreds digit
    assert machine.pc == 0x206
    assert executed == 3


def test_index_register_watchpoint_fires() -> None:
    """I watched; Annn setting a different value halts after the instruction."""
    machine = _paused_machine(bytes([0x60, 0x05, 0xA3, 0x00]))  # V0 = 5; I = 0x300
    i_id = machine.add_watchpoint(WatchTarget.index_register())
    machine.resume()
    executed = machine.advance(0.003)  # exactly 2 slots due
    assert machine.blocked_reason is BlockedReason.WATCHPOINT
    assert machine.triggered_watchpoints == (i_id,)
    assert machine.i == 0x300
    assert machine.pc == 0x204
    assert executed == 2


def test_writing_the_same_value_does_not_fire() -> None:
    """Fx33 writing the value a watched RAM byte already holds does not fire."""
    # I = 0x300; V0 = 0; Fx33 stores 0,0,0 — RAM[0x300] is already 0.
    machine = _paused_machine(bytes([0xA3, 0x00, 0x60, 0x00, 0xF0, 0x33]))
    machine.add_watchpoint(WatchTarget.memory(0x300))
    machine.resume()
    assert machine.advance(0.005) == 3  # all three instructions execute
    assert machine.state is ExecutionState.RUNNING  # nothing fired
    assert machine.triggered_watchpoints == ()


def test_fx0a_completion_fires_the_watchpoint() -> None:
    """A blocked Fx0A completing on key release counts as a change (D6)."""
    machine = _paused_machine(bytes([0xF0, 0x0A]))  # Fx0A at 0x200 (V0)
    v0_id = machine.add_watchpoint(WatchTarget.register(0))
    machine.resume()
    machine.advance(0.005)  # Fx0A executes and blocks; slots are consumed
    assert machine.state is ExecutionState.RUNNING
    assert machine.blocked_reason is BlockedReason.WAITING_FOR_KEY
    machine.press_key(1)
    machine.release_key(1)  # completion stores V0 = 1: a watched change
    assert machine.state is ExecutionState.PAUSED
    assert machine.blocked_reason is BlockedReason.WATCHPOINT
    assert machine.triggered_watchpoints == (v0_id,)
    assert machine.v_registers[0] == 1
    assert machine.pc == 0x202  # PC advanced past Fx0A


def test_step_reports_watchpoint_while_staying_paused() -> None:
    """A step that changes a watched value reports WATCHPOINT, stays PAUSED."""
    machine = _paused_machine(bytes([0x63, 0x05]))  # V3 = 5
    v3_id = machine.add_watchpoint(WatchTarget.register(3))
    machine.step_one()
    assert machine.state is ExecutionState.PAUSED  # step never changes state
    assert machine.blocked_reason is BlockedReason.WATCHPOINT
    assert machine.triggered_watchpoints == (v3_id,)
    assert machine.pc == 0x202
    assert machine.v_registers[3] == 5


def test_edit_updates_baseline_without_firing() -> None:
    """An edit refreshes the baseline silently; running on does not fire."""
    machine = _paused_machine(bytes([0x60, 0x01]))  # V0 = 1; V3 untouched
    machine.add_watchpoint(WatchTarget.register(3))
    machine.set_register(3, 5)  # edit: baseline refreshes to 5, no fire
    machine.resume()
    assert machine.advance(0.002) == 1
    assert machine.state is ExecutionState.RUNNING  # no false fire from 5
    assert machine.triggered_watchpoints == ()


def test_watchpoints_survive_reset_with_fresh_baselines() -> None:
    """Watchpoints remain after reset, with baselines from the reset state."""
    machine = _paused_machine(bytes([0x60, 0x01]))  # V0 = 1; V3 untouched
    v3_id = machine.add_watchpoint(WatchTarget.register(3))
    machine.set_register(3, 9)  # baseline -> 9 under the old state
    machine.reset()  # V3 cleared to 0; the baseline must refresh to 0
    assert machine.watchpoints == {v3_id: WatchTarget.register(3)}
    machine.resume()
    # A stale baseline (9 vs the reset value 0) would fire spuriously here.
    assert machine.advance(0.002) == 1
    assert machine.state is ExecutionState.RUNNING
    assert machine.triggered_watchpoints == ()


def test_watchpoints_survive_rom_load_with_fresh_baselines() -> None:
    """Watchpoints remain after ROM load, comparing against the new state."""
    machine = _paused_machine(bytes([0x63, 0x05]))
    ram_id = machine.add_watchpoint(WatchTarget.memory(0x300))
    machine.set_memory(0x300, 7)  # baseline -> 7 under the old RAM
    machine.load_rom(bytes([0x60, 0x64, 0xA3, 0x00, 0xF0, 0x33]))
    # New RAM: 0x300 = 0, so the refreshed baseline is 0; Fx33 writes 1.
    assert machine.watchpoints == {ram_id: WatchTarget.memory(0x300)}
    machine.resume()
    machine.advance(0.005)  # 3 slots; Fx33 changes 0x300 from 0 to 1
    assert machine.blocked_reason is BlockedReason.WATCHPOINT
    assert machine.triggered_watchpoints == (ram_id,)
    assert machine.memory_read(0x300) == 1


def test_unknown_watchpoint_removal_rejected() -> None:
    """An unknown id raises ValueError and leaves watchpoints unchanged."""
    machine = _paused_machine(bytes([0x60, 0x00]))
    watch_id = machine.add_watchpoint(WatchTarget.register(0))
    with pytest.raises(ValueError):
        machine.remove_watchpoint(watch_id + 999)
    assert machine.watchpoints == {watch_id: WatchTarget.register(0)}
    machine.remove_watchpoint(watch_id)
    assert machine.watchpoints == {}


def test_watchpoint_ids_are_unique_and_increasing() -> None:
    """Ids increase uniquely; the accessor returns a detached copy."""
    machine = _paused_machine(bytes([0x60, 0x00]))
    id_a = machine.add_watchpoint(WatchTarget.register(0))
    id_b = machine.add_watchpoint(WatchTarget.index_register())
    id_c = machine.add_watchpoint(WatchTarget.memory(0x300))
    assert id_a < id_b < id_c
    assert machine.watchpoints == {
        id_a: WatchTarget.register(0),
        id_b: WatchTarget.index_register(),
        id_c: WatchTarget.memory(0x300),
    }
    snapshot = machine.watchpoints
    snapshot[id_a] = WatchTarget.register(1)  # mutating the copy...
    assert machine.watchpoints[id_a] == WatchTarget.register(0)  # ...does not stick


def test_multiple_watchpoints_fire_together() -> None:
    """One instruction changing two watched values reports both ids."""
    machine = _paused_machine(bytes([0x60, 0x01, 0x61, 0x02, 0xA3, 0x00, 0xF1, 0x55]))
    ram_id = machine.add_watchpoint(WatchTarget.memory(0x300))
    ram_id2 = machine.add_watchpoint(WatchTarget.memory(0x301))
    machine.resume()
    executed = machine.advance(0.006)  # 4 slots; Fx55 writes both bytes
    assert machine.blocked_reason is BlockedReason.WATCHPOINT
    assert machine.triggered_watchpoints == (ram_id, ram_id2)
    assert machine.memory_read(0x300) == 1
    assert machine.memory_read(0x301) == 2
    assert executed == 4
