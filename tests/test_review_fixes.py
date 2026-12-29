"""Regression tests for the 2026-12-28 code-review findings.

Covers: 9xy_ low-nibble definition, Fx1E 16-bit wrap, advance() finite
validation, int-typed API validation, load_rom atomicity, disassembler
edge validation, and WatchTarget construction validation.
"""

import math

import pytest

from chip8.core.debug import WatchTarget, WatchTargetKind
from chip8.core.disasm import decode_opcode, disassemble_window
from chip8.core.machine import Machine
from chip8.core.opcode_table import lookup_opcode


def _machine_with(program: bytes) -> Machine:
    machine = Machine()
    machine.load_rom(program)
    return machine


def test_9xy1_is_a_noop_not_a_skip() -> None:
    """9xy1 (final digit 1) must not skip, even when Vx != Vy."""
    machine = _machine_with(bytes([0x90, 0x11, 0x61, 0x01]))
    machine._v_registers[0] = 1  # V0 != V1 (V1 == 0)
    machine.step_one()
    assert machine.pc == 0x202  # fell through to the next instruction


def test_9xy_nonzero_final_digit_disassembles_as_unknown() -> None:
    """Only 9xy0 is defined; 9xy1..9xyF decode to the UNKNOWN fallback."""
    assert lookup_opcode(0x9000).mnemonic == "SNE"
    for low in range(1, 16):
        assert lookup_opcode(0x9000 | low).mnemonic == "UNKNOWN"
        assert lookup_opcode(0x9000 | low).is_defined is False


def test_fx1e_wraps_at_16_bits() -> None:
    """Fx1E keeps overflow past 0xFFF but wraps past 0xFFFF."""
    machine = _machine_with(bytes([0xF1, 0x1E]))
    machine._i = 0xFFF0
    machine._v_registers[1] = 0x20
    machine.step_one()
    assert machine.i == 0x0010


@pytest.mark.parametrize("bad", [math.nan, math.inf, -math.inf])
def test_advance_rejects_non_finite_dt(bad: float) -> None:
    """advance(NaN/inf) raises ValueError and leaves the machine running."""
    machine = _machine_with(bytes([0x12, 0x00]))
    machine.resume()
    with pytest.raises(ValueError):
        machine.advance(bad)
    assert machine.state.name == "RUNNING"


@pytest.mark.parametrize(
    ("call",),
    [
        (lambda m: m.set_register(True, 1),),
        (lambda m: m.set_register(1.5, 1),),
        (lambda m: m.set_register(1, 1.5),),
        (lambda m: m.add_breakpoint(1.5),),
        (lambda m: m.add_breakpoint(True),),
        (lambda m: m.memory_read(1.5),),
        (lambda m: m.memory_range(1.5, 2),),
        (lambda m: m.memory_range(0, 1.5),),
        (lambda m: m.press_key(True),),
        (lambda m: m.set_rng_seed(1.5),),
        (lambda m: m.set_index(1.5),),
        (lambda m: m.set_delay_timer(1.5),),
    ],
)
def test_int_apis_reject_bool_and_float(call) -> None:
    """Bool/float indices raise ValueError, not TypeError or silent acceptance."""
    machine = _machine_with(bytes([0x12, 0x00]))
    with pytest.raises(ValueError):
        call(machine)


def test_set_speed_rejects_bool() -> None:
    machine = Machine()
    with pytest.raises(ValueError):
        machine.set_speed(True)
    assert machine.speed == 1.0


def test_load_rom_rejects_non_bytes_without_mutating_state() -> None:
    """load_rom('...') raises TypeError before any state is cleared."""
    machine = _machine_with(bytes([0x12, 0x00]))
    machine.resume()
    with pytest.raises(TypeError):
        machine.load_rom("not-bytes")  # type: ignore[arg-type]
    assert machine.state.name == "RUNNING"
    assert machine.pc == 0x200


def test_load_rom_accepts_bytearray() -> None:
    machine = Machine()
    machine.load_rom(bytearray([0x12, 0x00]))
    assert machine.pc == 0x200


def test_decode_opcode_rejects_out_of_range_address() -> None:
    with pytest.raises(ValueError):
        decode_opcode(0x1200, -5)
    with pytest.raises(ValueError):
        decode_opcode(0x1200, 0xFFF)
    with pytest.raises(ValueError):
        decode_opcode(0x1200, 1.5)  # type: ignore[arg-type]


def test_disassemble_window_clamps_center_0xfff_to_0xffe() -> None:
    """0xFFF is a reachable PC but not an instruction start; clamp, don't empty."""
    entries = disassemble_window(bytes(4096), 0xFFF, before=0, after=0)
    assert [e.address for e in entries] == [0xFFE]


def test_disassemble_window_rejects_short_memory() -> None:
    with pytest.raises(ValueError):
        disassemble_window(bytes(100), 0x200)


def test_lookup_opcode_rejects_non_int() -> None:
    with pytest.raises(ValueError):
        lookup_opcode(1.5)  # type: ignore[arg-type]


def test_watch_target_direct_construction_is_validated() -> None:
    with pytest.raises(ValueError):
        WatchTarget(WatchTargetKind.MEMORY, 0x1000)
    with pytest.raises(ValueError):
        WatchTarget(WatchTargetKind.V_REGISTER, True)  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        WatchTarget(WatchTargetKind.INDEX_REGISTER, 1)
    with pytest.raises(ValueError):
        WatchTarget.register(1.5)  # type: ignore[arg-type]
