"""Tests for speed configuration (task 2.1).

Spec `execution-timing`: "Speed setting" scenarios — default speed,
out-of-range rejection, and survival through reset and ROM loading. Design
decisions refer to `openspec/changes/timing-speed/design.md` (D2).
"""

import math

import pytest

from chip8.core.machine import (
    BASE_RATE_HZ,
    MAX_REAL_DT,
    MAX_SPEED,
    MIN_SPEED,
    TIMER_RATE_HZ,
    Machine,
)


def test_clock_constants_match_the_design() -> None:
    """The timing constants pin design decision 2 and the architecture."""
    assert BASE_RATE_HZ == 700
    assert TIMER_RATE_HZ == 60
    assert MIN_SPEED == 0.1
    assert MAX_SPEED == 100.0
    assert MAX_REAL_DT == 0.1


def test_default_speed_is_one() -> None:
    """A machine is created at speed 1.0."""
    assert Machine().speed == 1.0


def test_set_speed_accepts_values_in_range() -> None:
    """Any finite speed within MIN_SPEED..MAX_SPEED is accepted."""
    machine = Machine()
    machine.set_speed(3.0)
    assert machine.speed == 3.0
    machine.set_speed(MIN_SPEED)
    assert machine.speed == MIN_SPEED
    machine.set_speed(MAX_SPEED)
    assert machine.speed == MAX_SPEED


@pytest.mark.parametrize("bad", [0.0, -1.0, MIN_SPEED - 0.001, MAX_SPEED + 0.001, 1000.0])
def test_out_of_range_speed_rejected(bad: float) -> None:
    """Out-of-range speeds raise ValueError and leave the speed unchanged."""
    machine = Machine()
    machine.set_speed(2.0)
    with pytest.raises(ValueError):
        machine.set_speed(bad)
    assert machine.speed == 2.0


@pytest.mark.parametrize("bad", [math.nan, math.inf, -math.inf])
def test_non_finite_speed_rejected(bad: float) -> None:
    """NaN and infinities raise ValueError; the speed stays at its default."""
    machine = Machine()
    with pytest.raises(ValueError):
        machine.set_speed(bad)
    assert machine.speed == 1.0


def test_speed_survives_reset() -> None:
    """Speed is configuration: reset keeps it (spec scenario)."""
    machine = Machine()
    machine.set_speed(3.0)
    machine.reset()
    assert machine.speed == 3.0


def test_speed_survives_rom_load() -> None:
    """Speed is configuration: loading a ROM keeps it."""
    machine = Machine()
    machine.set_speed(2.5)
    machine.load_rom(bytes([0x60, 0x42]))
    assert machine.speed == 2.5
