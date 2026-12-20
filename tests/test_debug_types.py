"""Tests for the control/debug vocabulary module (task 1.1; design decision 3).

Spec `debug-control` references these types throughout; this module pins their
construction, validation, equality, and hashability so the Phase 2 machine
code and Phase 4 GUI can rely on them.
"""

import pytest

from chip8.core.debug import (
    BlockedReason,
    DebugError,
    ExecutionState,
    WatchTarget,
    WatchTargetKind,
)


def test_debug_error_is_an_exception() -> None:
    """DebugError exists as a typed exception callers can catch."""
    assert issubclass(DebugError, Exception)
    with pytest.raises(DebugError):
        raise DebugError("editing while running")


def test_execution_state_members() -> None:
    """The execution state is exactly RUNNING and PAUSED (architecture §16)."""
    assert {member.name for member in ExecutionState} == {"RUNNING", "PAUSED"}


def test_blocked_reason_members() -> None:
    """The blocked reasons are NONE, BREAKPOINT, WATCHPOINT, WAITING_FOR_KEY."""
    assert {member.name for member in BlockedReason} == {
        "NONE",
        "BREAKPOINT",
        "WATCHPOINT",
        "WAITING_FOR_KEY",
    }


def test_register_target_construction() -> None:
    """A V-register target carries its index and kind."""
    target = WatchTarget.register(3)
    assert target.kind is WatchTargetKind.V_REGISTER
    assert target.index == 3


def test_register_target_bounds() -> None:
    """V-register indices outside 0-15 are rejected with ValueError."""
    for bad in (-1, 16, 100):
        with pytest.raises(ValueError, match="out of range"):
            WatchTarget.register(bad)


def test_index_register_target() -> None:
    """The index-register target is a distinct kind with no index."""
    target = WatchTarget.index_register()
    assert target.kind is WatchTargetKind.INDEX_REGISTER
    assert target.index == 0
    assert target != WatchTarget.register(0)


def test_memory_target_construction_and_bounds() -> None:
    """RAM targets span 0x000-0xFFF; anything else raises ValueError."""
    low = WatchTarget.memory(0x000)
    high = WatchTarget.memory(0xFFF)
    assert low.kind is WatchTargetKind.MEMORY
    assert low.index == 0x000
    assert high.index == 0xFFF
    for bad in (-1, 0x1000, 0x2000):
        with pytest.raises(ValueError, match="out of range"):
            WatchTarget.memory(bad)


def test_targets_are_hashable_and_comparable() -> None:
    """Frozen targets support equality, hashing, and set membership."""
    a = WatchTarget.register(5)
    b = WatchTarget.register(5)
    c = WatchTarget.memory(5)
    assert a == b
    assert a != c  # same index, different kind: not equal
    assert len({a, b, c, WatchTarget.index_register()}) == 3
    assert hash(a) == hash(b)
