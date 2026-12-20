"""Tests for the headless ROM regression helpers (task 5.1; task 4.1).

Design decision 12: capped execution, deterministic display serialization,
SHA-256 goldens, ASCII art for visual inspection. Verified here on the
splash smoke ROM with its documented 39-cycle count: the helper runs the
machine end-to-end and the display hash is stable across repeated runs.

Timing-speed design decision 11 (task 4.1): the clocked runner resumes and
advances in fixed 1/60 s frames until the display settles or the cap is
reached, with optional scripted key events at given virtual times. Verified
here on the splash smoke ROM: repeated clocked runs are deterministic and
bounded, the clocked display matches the step-driven one, and the key
script drives a blocked Fx0A to completion.
"""

import pytest
from rom_runner import (
    DEFAULT_MAX_FRAMES,
    display_ascii,
    display_bytes,
    display_hash,
    load_rom_file,
    run_capped,
    run_clocked,
    run_until_stable,
)

from chip8.core.debug import BlockedReason, ExecutionState
from chip8.core.machine import Machine

SPLASH_ROM = "1-chip8-logo.ch8"
SPLASH_CYCLES = 39  # documented cycle count per the suite README


def test_splash_capped_run_is_deterministic() -> None:
    """Repeated capped runs of the splash ROM produce the same display hash."""
    hashes = set()
    for _ in range(3):
        machine = load_rom_file(SPLASH_ROM)
        executed = run_capped(machine, SPLASH_CYCLES)
        assert executed == SPLASH_CYCLES
        hashes.add(display_hash(machine))
    assert len(hashes) == 1


def test_splash_display_is_not_blank() -> None:
    """The logo actually drew something within 39 cycles."""
    machine = load_rom_file(SPLASH_ROM)
    run_capped(machine, SPLASH_CYCLES)
    assert any(display_bytes(machine))


def test_ascii_dump_has_display_shape() -> None:
    """The dump is 32 rows of 64 characters with visible drawn pixels."""
    machine = load_rom_file(SPLASH_ROM)
    run_capped(machine, SPLASH_CYCLES)
    art = display_ascii(machine)
    rows = art.splitlines()
    assert len(rows) == 32
    assert all(len(row) == 64 for row in rows)
    assert "#" in art


def test_serialization_matches_machine_display() -> None:
    """display_bytes is exactly the machine's row-major display buffer."""
    machine = load_rom_file(SPLASH_ROM)
    run_capped(machine, SPLASH_CYCLES)
    assert display_bytes(machine) == machine.display


def test_run_until_stable_is_deterministic_and_bounded() -> None:
    """The stability loop terminates within the cap and converges."""
    hashes = set()
    for _ in range(2):
        machine = load_rom_file(SPLASH_ROM)
        executed = run_until_stable(machine, 5_000, 200)
        assert 0 < executed <= 5_000
        hashes.add(display_hash(machine))
    assert len(hashes) == 1


def test_clocked_splash_run_is_deterministic() -> None:
    """Repeated clocked runs of the splash ROM produce the same display hash."""
    hashes = set()
    for _ in range(3):
        machine = load_rom_file(SPLASH_ROM)
        frames = run_clocked(machine)
        assert 0 < frames <= DEFAULT_MAX_FRAMES
        hashes.add(display_hash(machine))
    assert len(hashes) == 1


def test_clocked_splash_matches_step_driven_display() -> None:
    """The clocked and step-driven runners settle on the same final display."""
    clocked = load_rom_file(SPLASH_ROM)
    run_clocked(clocked)
    stepped = load_rom_file(SPLASH_ROM)
    run_until_stable(stepped, 5_000, 200)
    assert display_hash(clocked) == display_hash(stepped)


def test_clocked_key_script_completes_fx0a() -> None:
    """Scripted press/release at virtual times complete a blocked Fx0A."""
    machine = Machine()
    machine.load_rom(bytes([0xF0, 0x0A]))  # Fx0A at 0x200
    frames = run_clocked(
        machine,
        key_script=((0.05, 1, "press"), (0.15, 1, "release")),
        stable_frames=5,
    )
    assert machine.v_registers[0] == 1  # the released key was captured
    assert frames <= DEFAULT_MAX_FRAMES


def test_clocked_key_script_validates_events() -> None:
    """Bad actions, negative times, and a zero frame step raise ValueError."""
    machine = load_rom_file(SPLASH_ROM)
    with pytest.raises(ValueError):
        run_clocked(machine, key_script=((0.0, 1, "hold"),))
    with pytest.raises(ValueError):
        run_clocked(machine, key_script=((-0.1, 1, "press"),))
    with pytest.raises(ValueError):
        run_clocked(machine, frame_dt=0)
    assert machine.state is ExecutionState.PAUSED  # nothing ran


def test_clocked_run_stops_at_a_debug_halt() -> None:
    """A breakpoint halt ends the clocked run instead of spinning to the cap."""
    machine = Machine()
    machine.load_rom(bytes([0x60, 0x01, 0x60, 0x02]))  # two instructions
    machine.add_breakpoint(0x202)
    frames = run_clocked(machine, stable_frames=5)
    assert frames == 1  # slot 1 runs; slot 2 halts at the breakpoint
    assert machine.state is ExecutionState.PAUSED
    assert machine.blocked_reason is BlockedReason.BREAKPOINT
