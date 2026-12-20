"""Tests for the execution primitive and the 0-family/jump/stack opcodes.

Task 3.1. Spec `core-emulation`: "Standard instruction set" (0nnn ignored,
undefined opcodes skipped), "Call stack semantics" (call/return, overflow
wrap, underflow safety), and CLS from "Draw and display semantics". Design
decisions 2 (step_one), 3 (dispatch), 5 (SP wraps mod 16), 10 (undefined
no-ops). Bnnn uses the approved arithmetic nnn + V0 masked to 12 bits
(architecture §16).
"""

from chip8.core.machine import DISPLAY_HEIGHT, DISPLAY_WIDTH, Machine
from chip8.core.rom import ROM_LOAD_ADDRESS


def _machine_with(program: bytes) -> Machine:
    """A machine with `program` loaded at 0x200 and the PC ready to run."""
    machine = Machine()
    machine.load_rom(program)
    return machine


def test_cls_clears_display() -> None:
    """00E0 clears every pixel; the PC advances by 2."""
    machine = _machine_with(bytes([0x00, 0xE0]))
    machine._display[0] = 1
    machine._display[-1] = 1
    machine.step_one()
    assert machine.display == bytes(DISPLAY_WIDTH * DISPLAY_HEIGHT)
    assert machine.pc == 0x202


def test_jump_sets_pc() -> None:
    """1nnn sets the PC to nnn."""
    machine = _machine_with(bytes([0x12, 0x34]))
    machine.step_one()
    assert machine.pc == 0x234


def test_call_pushes_return_address_and_jumps() -> None:
    """2nnn pushes PC+2 (the instruction after the call) and jumps to nnn."""
    machine = _machine_with(bytes([0x22, 0x06]))
    machine.step_one()
    assert machine.pc == 0x206
    assert machine.sp == 1
    assert machine.stack[0] == 0x202


def test_return_pops_to_caller() -> None:
    """00EE pops the return address into the PC and decrements SP."""
    # 0x200: CALL 0x206; 0x206: RET.
    machine = _machine_with(bytes([0x22, 0x06, 0x00, 0x00, 0x00, 0x00, 0x00, 0xEE]))
    machine.step_one()  # CALL -> pc 0x206, sp 1, stack[0] = 0x202
    machine.step_one()  # RET -> pc 0x202, sp 0
    assert machine.pc == 0x202
    assert machine.sp == 0


def test_sys_0nnn_is_noop_skip() -> None:
    """0nnn (other than 00E0/00EE) advances the PC by 2 without jumping."""
    machine = _machine_with(bytes([0x01, 0x23]))
    machine.step_one()
    assert machine.pc == 0x202


def test_bnnn_jumps_to_nnn_plus_v0() -> None:
    """Bnnn jumps to nnn + V0 (V0 poked: 6xkk lands in task 3.2)."""
    machine = _machine_with(bytes([0xB1, 0x23]))
    machine._v_registers[0] = 5
    machine.step_one()
    assert machine.pc == 0x128


def test_bnnn_address_is_masked_to_12_bits() -> None:
    """Bnnn arithmetic wraps past the top of RAM: (0xFFF + 0xFF) & 0xFFF."""
    machine = _machine_with(bytes([0xBF, 0xFF]))
    machine._v_registers[0] = 0xFF
    machine.step_one()
    assert machine.pc == 0x0FE


def test_stack_overflow_wraps_and_overwrites_oldest() -> None:
    """17 chained CALLs: the 17th overwrites stack slot 0 without error."""
    # Each CALL targets the next instruction, so return addresses climb:
    # 0x202, 0x204, ... The 17th CALL wraps SP to 0 and overwrites slot 0.
    calls = bytearray()
    for index in range(17):
        address = ROM_LOAD_ADDRESS + 2 * index
        target = address + 2
        calls += bytes([0x20 | (target >> 8), target & 0xFF])
    machine = _machine_with(bytes(calls))
    for _ in range(17):
        machine.step_one()
    assert machine.sp == 1
    assert machine.stack[0] == ROM_LOAD_ADDRESS + 2 * 16 + 2  # overwritten
    assert machine.stack[15] == ROM_LOAD_ADDRESS + 2 * 15 + 2


def test_stack_underflow_does_not_crash() -> None:
    """RET on an empty stack wraps SP to 15 and takes that slot's value."""
    machine = _machine_with(bytes([0x00, 0xEE]))
    machine.step_one()
    assert machine.sp == 15
    assert machine.pc == 0  # never-written slot holds 0


def test_undefined_opcodes_are_noops() -> None:
    """Combinations outside Cowgod §3.1 advance the PC by 2, changing nothing.

    8xyF, Ex12, and Fx00 are undefined regardless of which groups later
    tasks implement, so this stays valid through the whole change.
    """
    for opcode in (0x8FFF, 0xE112, 0xF000):
        machine = _machine_with(bytes([opcode >> 8, opcode & 0xFF]))
        registers_before = machine.v_registers
        machine.step_one()
        assert machine.pc == 0x202
        assert machine.v_registers == registers_before
