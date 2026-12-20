"""Tests for register, skip, and arithmetic/logic opcodes (task 3.2).

Spec `core-emulation`: "Standard instruction set" — flag behavior per Cowgod
§3.1 (8xy4 carry; 8xy5/8xy7 not-borrow; 8xy6/8xyE shifted-out bit; 7xkk
leaves VF alone), and the rule that all operand reads complete before any
result or flag write (design decision 3): the flags-test failure mode of
using VF as an vX/vY operand.

Register setup pokes V-registers directly to isolate the opcode under test;
6xkk gets its own test below.
"""

from chip8.core.machine import Machine


def _machine_with(program: bytes) -> Machine:
    """A machine with `program` loaded at 0x200 and the PC ready to run."""
    machine = Machine()
    machine.load_rom(program)
    return machine


# -- 3xkk / 4xkk: skip on equal / not equal to a constant -------------------


def test_3xkk_skips_when_equal() -> None:
    """3xkk takes the skip when Vx == kk (PC jumps past the next instruction)."""
    machine = _machine_with(bytes([0x31, 0x05, 0x61, 0x09]))
    machine._v_registers[1] = 5
    machine.step_one()
    assert machine.pc == 0x204


def test_3xkk_does_not_skip_when_unequal() -> None:
    """3xkk falls through when Vx != kk."""
    machine = _machine_with(bytes([0x31, 0x05, 0x61, 0x09]))
    machine._v_registers[1] = 6
    machine.step_one()
    assert machine.pc == 0x202
    machine.step_one()  # 61 09 executes
    assert machine.v_registers[1] == 9


def test_4xkk_skips_when_not_equal() -> None:
    """4xkk takes the skip when Vx != kk."""
    machine = _machine_with(bytes([0x41, 0x05, 0x61, 0x09]))
    machine._v_registers[1] = 6
    machine.step_one()
    assert machine.pc == 0x204


def test_4xkk_does_not_skip_when_equal() -> None:
    """4xkk falls through when Vx == kk."""
    machine = _machine_with(bytes([0x41, 0x05, 0x61, 0x09]))
    machine._v_registers[1] = 5
    machine.step_one()
    assert machine.pc == 0x202


# -- 5xy0 / 9xy0: skip on register comparison -------------------------------


def test_5xy0_skips_when_registers_equal() -> None:
    """5xy0 takes the skip when Vx == Vy."""
    machine = _machine_with(bytes([0x51, 0x20, 0x61, 0x09]))
    machine._v_registers[1] = 7
    machine._v_registers[2] = 7
    machine.step_one()
    assert machine.pc == 0x204


def test_5xy0_does_not_skip_when_registers_differ() -> None:
    """5xy0 falls through when Vx != Vy."""
    machine = _machine_with(bytes([0x51, 0x20, 0x61, 0x09]))
    machine._v_registers[1] = 7
    machine._v_registers[2] = 8
    machine.step_one()
    assert machine.pc == 0x202


def test_5xy_nonzero_is_a_noop() -> None:
    """5xyN with N != 0 is undefined: PC advances by 2, nothing else changes."""
    machine = _machine_with(bytes([0x51, 0x21]))
    machine._v_registers[1] = 7
    machine._v_registers[2] = 7
    machine.step_one()
    assert machine.pc == 0x202
    assert machine.v_registers[1] == 7


def test_9xy0_skips_when_registers_differ() -> None:
    """9xy0 takes the skip when Vx != Vy."""
    machine = _machine_with(bytes([0x91, 0x20, 0x61, 0x09]))
    machine._v_registers[1] = 7
    machine._v_registers[2] = 8
    machine.step_one()
    assert machine.pc == 0x204


def test_9xy0_does_not_skip_when_equal() -> None:
    """9xy0 falls through when Vx == Vy."""
    machine = _machine_with(bytes([0x91, 0x20, 0x61, 0x09]))
    machine._v_registers[1] = 7
    machine._v_registers[2] = 7
    machine.step_one()
    assert machine.pc == 0x202


# -- 6xkk / 7xkk: load and add constant -------------------------------------


def test_6xkk_loads_constant() -> None:
    """6xkk stores kk into Vx."""
    machine = _machine_with(bytes([0x63, 0xAB]))
    machine.step_one()
    assert machine.v_registers[3] == 0xAB
    assert machine.pc == 0x202


def test_7xkk_adds_wrapping_and_leaves_vf_alone() -> None:
    """7xkk wraps at 8 bits and never touches VF (flags test)."""
    machine = _machine_with(bytes([0x72, 0xFF]))
    machine._v_registers[2] = 0x10
    machine._v_registers[0xF] = 0xEE
    machine.step_one()
    assert machine.v_registers[2] == 0x0F  # (0x10 + 0xFF) & 0xFF
    assert machine.v_registers[0xF] == 0xEE


# -- 8xy0-8xy3: logic, VF untouched -----------------------------------------


def test_8xy0_copies_and_leaves_vf_alone() -> None:
    """8xy0 sets Vx = Vy without touching VF."""
    machine = _machine_with(bytes([0x81, 0x20]))
    machine._v_registers[1] = 0x42
    machine._v_registers[2] = 0x99
    machine._v_registers[0xF] = 0x77
    machine.step_one()
    assert machine.v_registers[1] == 0x99
    assert machine.v_registers[0xF] == 0x77


def test_8xy1_or() -> None:
    """8xy1 sets Vx = Vx | Vy; VF untouched."""
    machine = _machine_with(bytes([0x81, 0x21]))
    machine._v_registers[1] = 0b1100
    machine._v_registers[2] = 0b1010
    machine._v_registers[0xF] = 0x33
    machine.step_one()
    assert machine.v_registers[1] == 0b1110
    assert machine.v_registers[0xF] == 0x33


def test_8xy2_and() -> None:
    """8xy2 sets Vx = Vx & Vy; VF untouched."""
    machine = _machine_with(bytes([0x81, 0x22]))
    machine._v_registers[1] = 0b1100
    machine._v_registers[2] = 0b1010
    machine._v_registers[0xF] = 0x33
    machine.step_one()
    assert machine.v_registers[1] == 0b1000
    assert machine.v_registers[0xF] == 0x33


def test_8xy3_xor() -> None:
    """8xy3 sets Vx = Vx ^ Vy; VF untouched."""
    machine = _machine_with(bytes([0x81, 0x23]))
    machine._v_registers[1] = 0b1100
    machine._v_registers[2] = 0b1010
    machine._v_registers[0xF] = 0x33
    machine.step_one()
    assert machine.v_registers[1] == 0b0110
    assert machine.v_registers[0xF] == 0x33


# -- 8xy4: addition with carry ----------------------------------------------


def test_8xy4_sets_carry_on_overflow() -> None:
    """8xy4 sets VF = 1 when the sum exceeds 255, and wraps Vx."""
    machine = _machine_with(bytes([0x81, 0x24]))
    machine._v_registers[1] = 0xFF
    machine._v_registers[2] = 0x01
    machine.step_one()
    assert machine.v_registers[1] == 0x00
    assert machine.v_registers[0xF] == 1


def test_8xy4_clears_carry_without_overflow() -> None:
    """8xy4 sets VF = 0 when the sum fits in 8 bits."""
    machine = _machine_with(bytes([0x81, 0x24]))
    machine._v_registers[1] = 0x10
    machine._v_registers[2] = 0x20
    machine._v_registers[0xF] = 1
    machine.step_one()
    assert machine.v_registers[1] == 0x30
    assert machine.v_registers[0xF] == 0


def test_8xy4_reads_vy_before_writing_the_flag() -> None:
    """Flags-test failure mode: 8xy4 with y = F must read VF as an operand first."""
    machine = _machine_with(bytes([0x81, 0xF4]))
    machine._v_registers[1] = 0x80
    machine._v_registers[0xF] = 0x80
    machine.step_one()
    # V1 = 0x80 + 0x80 = 0x100 -> V1 = 0x00, VF = 1 (carry), not the stale 0x80.
    assert machine.v_registers[1] == 0x00
    assert machine.v_registers[0xF] == 1


def test_8xy4_with_vx_as_vf_keeps_flag_meaning() -> None:
    """Builder decision: the flag write is last, so 8xF4 leaves VF = carry."""
    machine = _machine_with(bytes([0x8F, 0x24]))
    machine._v_registers[0xF] = 0x80
    machine._v_registers[2] = 0x80
    machine.step_one()
    assert machine.v_registers[0xF] == 1


# -- 8xy5 / 8xy7: subtraction with not-borrow -------------------------------


def test_8xy5_sets_not_borrow_when_no_borrow() -> None:
    """8xy5 sets VF = 1 when Vx >= Vy (no borrow)."""
    machine = _machine_with(bytes([0x81, 0x25]))
    machine._v_registers[1] = 0x30
    machine._v_registers[2] = 0x20
    machine.step_one()
    assert machine.v_registers[1] == 0x10
    assert machine.v_registers[0xF] == 1


def test_8xy5_clears_not_borrow_on_borrow() -> None:
    """8xy5 sets VF = 0 when Vx < Vy (borrow), wrapping Vx."""
    machine = _machine_with(bytes([0x81, 0x25]))
    machine._v_registers[1] = 0x20
    machine._v_registers[2] = 0x30
    machine._v_registers[0xF] = 1
    machine.step_one()
    assert machine.v_registers[1] == 0xF0  # (0x20 - 0x30) & 0xFF
    assert machine.v_registers[0xF] == 0


def test_8xy7_subtracts_reversed_with_not_borrow() -> None:
    """8xy7 sets Vx = Vy - Vx; VF = 1 when Vy >= Vx."""
    machine = _machine_with(bytes([0x81, 0x27]))
    machine._v_registers[1] = 0x20
    machine._v_registers[2] = 0x30
    machine.step_one()
    assert machine.v_registers[1] == 0x10
    assert machine.v_registers[0xF] == 1


def test_8xy7_clears_not_borrow_on_borrow() -> None:
    """8xy7 sets VF = 0 when Vy < Vx."""
    machine = _machine_with(bytes([0x81, 0x27]))
    machine._v_registers[1] = 0x30
    machine._v_registers[2] = 0x20
    machine._v_registers[0xF] = 1
    machine.step_one()
    assert machine.v_registers[1] == 0xF0  # (0x20 - 0x30) & 0xFF
    assert machine.v_registers[0xF] == 0


# -- 8xy6 / 8xyE: shifts with the shifted-out bit ---------------------------


def test_8xy6_shifts_right_and_sets_vf_from_lsb() -> None:
    """8xy6 shifts Vx right; VF = the shifted-out LSB (before the shift)."""
    machine = _machine_with(bytes([0x81, 0x26]))
    machine._v_registers[1] = 0b1001
    machine.step_one()
    assert machine.v_registers[1] == 0b0100
    assert machine.v_registers[0xF] == 1


def test_8xy6_clears_vf_for_an_even_value() -> None:
    """8xy6 sets VF = 0 when the LSB was 0."""
    machine = _machine_with(bytes([0x81, 0x26]))
    machine._v_registers[1] = 0b0100
    machine._v_registers[0xF] = 1
    machine.step_one()
    assert machine.v_registers[1] == 0b0010
    assert machine.v_registers[0xF] == 0


def test_8xye_shifts_left_and_sets_vf_from_msb() -> None:
    """8xyE shifts Vx left; VF = the shifted-out MSB (before the shift)."""
    machine = _machine_with(bytes([0x81, 0x2E]))
    machine._v_registers[1] = 0xC0  # bit 7 set
    machine.step_one()
    assert machine.v_registers[1] == 0x80
    assert machine.v_registers[0xF] == 1


def test_8xye_clears_vf_when_msb_was_zero() -> None:
    """8xyE sets VF = 0 when the MSB was 0."""
    machine = _machine_with(bytes([0x81, 0x2E]))
    machine._v_registers[1] = 0b0100
    machine._v_registers[0xF] = 1
    machine.step_one()
    assert machine.v_registers[1] == 0b1000
    assert machine.v_registers[0xF] == 0


def test_shift_with_vx_as_vf_keeps_flag_meaning() -> None:
    """Builder decision: the flag write is last, so 8xFE leaves VF = old LSB."""
    machine = _machine_with(bytes([0x8F, 0x26]))
    machine._v_registers[0xF] = 0b1001
    machine.step_one()
    assert machine.v_registers[0xF] == 1


# -- undefined 8xyF ----------------------------------------------------------


def test_8xyf_is_a_noop() -> None:
    """8xyF is outside Cowgod §3.1: PC advances by 2, registers unchanged."""
    machine = _machine_with(bytes([0x81, 0x2F]))
    machine._v_registers[1] = 5
    machine._v_registers[2] = 7
    machine.step_one()
    assert machine.v_registers[1] == 5
    assert machine.pc == 0x202
