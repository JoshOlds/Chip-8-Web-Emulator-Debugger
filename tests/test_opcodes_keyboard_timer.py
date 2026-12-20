"""Tests for keyboard and timer opcodes (task 3.5).

Spec `core-emulation`: "Keyboard input semantics" — Ex9E/ExA1 skips, Fx0A
blocks until a key is pressed, waits for that key's release, then stores the
key in Vx (design decision 4: the lowest-numbered down key is captured), and
"Timer and sound registers" — Fx07/Fx15/Fx18. Timers never decrement in
Phase 1, so a set-then-read round trip is exact.
"""

import pytest

from chip8.core.machine import Machine


def _machine_with(program: bytes) -> Machine:
    """A machine with `program` loaded at 0x200 and the PC ready to run."""
    machine = Machine()
    machine.load_rom(program)
    return machine


# -- press/release key state -------------------------------------------------


def test_press_and_release_change_key_state() -> None:
    """press_key/release_key are the only way key states change."""
    machine = _machine_with(bytes([0x00, 0x00]))
    machine.press_key(5)
    assert machine.keys[5] is True
    machine.release_key(5)
    assert machine.keys[5] is False


def test_key_commands_reject_out_of_range() -> None:
    """Keys outside 0..15 raise ValueError and change nothing."""
    machine = _machine_with(bytes([0x00, 0x00]))
    for bad in (-1, 16, 100):
        with pytest.raises(ValueError):
            machine.press_key(bad)
        with pytest.raises(ValueError):
            machine.release_key(bad)
    assert not any(machine.keys)


# -- Ex9E / ExA1 skips -------------------------------------------------------


def test_ex9e_skips_when_key_down() -> None:
    """Ex9E skips the next instruction while the named key is down."""
    machine = _machine_with(bytes([0xE1, 0x9E, 0x61, 0x09]))
    machine.press_key(1)
    machine._v_registers[1] = 1
    machine.step_one()
    assert machine.pc == 0x204


def test_ex9e_does_not_skip_when_key_up() -> None:
    """Ex9E falls through while the named key is up."""
    machine = _machine_with(bytes([0xE1, 0x9E, 0x61, 0x09]))
    machine._v_registers[1] = 1
    machine.step_one()
    assert machine.pc == 0x202


def test_exa1_skips_when_key_up() -> None:
    """ExA1 skips the next instruction while the named key is up."""
    machine = _machine_with(bytes([0xE1, 0xA1, 0x61, 0x09]))
    machine._v_registers[1] = 1
    machine.step_one()
    assert machine.pc == 0x204


def test_exa1_does_not_skip_when_key_down() -> None:
    """ExA1 falls through while the named key is down."""
    machine = _machine_with(bytes([0xE1, 0xA1, 0x61, 0x09]))
    machine.press_key(1)
    machine._v_registers[1] = 1
    machine.step_one()
    assert machine.pc == 0x202


def test_ex_key_is_named_by_low_nibble_of_vx() -> None:
    """Vx = 0x13 names key 3: Ex9E skips only while key 3 is down."""
    machine = _machine_with(bytes([0xE1, 0x9E, 0x61, 0x09]))
    machine.press_key(3)
    machine._v_registers[1] = 0x13
    machine.step_one()
    assert machine.pc == 0x204


def test_undefined_ex_combinations_are_noops() -> None:
    """Ex_ combinations other than 9E/A1 change nothing."""
    machine = _machine_with(bytes([0xE1, 0x9D]))
    machine.press_key(1)
    machine._v_registers[1] = 1
    machine.step_one()
    assert machine.pc == 0x202


# -- Fx0A block/press/release sequence ---------------------------------------


def test_fx0a_full_block_press_release_sequence() -> None:
    """PC freezes at Fx0A until press; resume only after release; Vx = key."""
    # 0x200: Fx0A; 0x202: 6xkk marker.
    machine = _machine_with(bytes([0xF2, 0x0A, 0x63, 0x09]))
    machine.step_one()  # Fx0A with no key down: block
    assert machine.pc == 0x200  # PC frozen at the Fx0A instruction
    machine.step_one()  # still blocked: nothing executes
    assert machine.pc == 0x200
    assert machine.v_registers[2] == 0
    machine.press_key(4)  # captured; now waiting for release
    machine.step_one()  # still blocked
    assert machine.pc == 0x200
    assert machine.v_registers[2] == 0
    machine.release_key(4)  # captured key released: resume
    assert machine.pc == 0x202  # PC advanced past Fx0A
    assert machine.v_registers[2] == 4
    machine.step_one()  # 63 09 executes
    assert machine.v_registers[3] == 9


def test_fx0a_captures_key_already_down() -> None:
    """A key pressed before Fx0A executes is captured immediately (VIP scan)."""
    machine = _machine_with(bytes([0xF2, 0x0A]))
    machine.press_key(6)
    machine.step_one()  # Fx0A captures key 6, waits for its release
    assert machine.pc == 0x200
    machine.release_key(6)
    assert machine.v_registers[2] == 6
    assert machine.pc == 0x202


def test_fx0a_captures_lowest_numbered_down_key() -> None:
    """Several keys down when Fx0A executes: the lowest-numbered is captured."""
    machine = _machine_with(bytes([0xF2, 0x0A]))
    machine.press_key(7)
    machine.press_key(2)
    machine.press_key(13)
    machine.step_one()  # captures key 2 (lowest down)
    machine.release_key(7)  # a different key: still blocked
    machine.step_one()
    assert machine.v_registers[2] == 0
    machine.release_key(2)  # the captured key: resume
    assert machine.v_registers[2] == 2
    assert machine.pc == 0x202


def test_fx0a_first_press_decides_the_capture() -> None:
    """During the press phase the first press triggers the capture scan."""
    machine = _machine_with(bytes([0xF2, 0x0A]))
    machine.step_one()  # block, waiting for a press
    machine.press_key(9)  # captures 9; now waiting for its release
    machine.press_key(1)  # a later press does not re-capture
    machine.release_key(1)  # wrong key: still blocked
    machine.step_one()
    assert machine.v_registers[2] == 0
    machine.release_key(9)
    assert machine.v_registers[2] == 9


def test_reset_drops_a_pending_fx0a_wait() -> None:
    """Reset during an Fx0A block leaves no zombie wait state behind."""
    machine = _machine_with(bytes([0xF2, 0x0A, 0x63, 0x09]))
    machine.step_one()  # Fx0A blocks, waiting for a press
    machine.press_key(4)  # captured; now waiting for release
    machine.reset()
    machine.release_key(4)  # stale release must not resume anything
    assert machine.pc == 0x200
    assert machine.v_registers[2] == 0


# -- Fx07 / Fx15 / Fx18 timers -----------------------------------------------


def test_delay_timer_round_trip() -> None:
    """Fx15 sets the delay timer; Fx07 reads it back (set 42, read 42)."""
    # 0x200: 6xkk (V2 = 42); 0x202: Fx15; 0x204: Fx07.
    machine = _machine_with(bytes([0x62, 0x2A, 0xF2, 0x15, 0xF2, 0x07]))
    machine.step_one()  # V2 = 42
    machine.step_one()  # delay timer = 42
    assert machine.delay_timer == 42
    machine.step_one()  # V2 = delay timer
    assert machine.v_registers[2] == 42


def test_fx18_sets_sound_timer() -> None:
    """Fx18 stores Vx into the sound timer."""
    machine = _machine_with(bytes([0x61, 0x07, 0xF1, 0x18]))
    machine.step_one()  # V1 = 7
    machine.step_one()  # sound timer = 7
    assert machine.sound_timer == 7


def test_fx07_reads_zero_delay_timer() -> None:
    """Fx07 with an untouched delay timer reads 0."""
    machine = _machine_with(bytes([0xF2, 0x07]))
    machine.step_one()
    assert machine.v_registers[2] == 0
