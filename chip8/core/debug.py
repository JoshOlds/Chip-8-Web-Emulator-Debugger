"""Control and debug vocabulary for the emulation core (design decision 3).

These are the public types the debugger (Phase 4) imports without pulling in
the executor: the typed error for illegal debug operations, the execution
state and blocked-reason enums, and the frozen watch targets. All logic stays
in `Machine` (architecture §8); this module is vocabulary only.

Standard library only; it never imports Qt (spec `core-isolation`).
"""

# Python 3.13 compatibility shim (the Pyodide runtime ships 3.13): PEP 649
# deferred annotation evaluation is 3.14+, and `WatchTarget`'s class-body
# methods annotate their return as `WatchTarget` — a forward reference that
# only imports on 3.14+ without this. Behavior-preserving: nothing in the
# core introspects annotations at runtime.
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class DebugError(Exception):
    """Raised when a debug operation is illegal in the current state.

    The canonical case is editing machine state while the machine is RUNNING
    (spec `debug-control`: "Edits only while paused"); stepping while running
    is rejected the same way.
    """


class ExecutionState(Enum):
    """Whether the machine is executing instructions (architecture §16)."""

    RUNNING = "running"
    PAUSED = "paused"


class BlockedReason(Enum):
    """Why execution is stopped, reported by `Machine.blocked_reason`.

    BREAKPOINT/WATCHPOINT follow an automatic halt; WAITING_FOR_KEY is derived
    while Fx0A blocks the CPU (whether running or paused); NONE otherwise.
    """

    NONE = "none"
    BREAKPOINT = "breakpoint"
    WATCHPOINT = "watchpoint"
    WAITING_FOR_KEY = "waiting_for_key"


class WatchTargetKind(Enum):
    """The kind of value a watchpoint watches."""

    V_REGISTER = "v_register"
    INDEX_REGISTER = "index_register"
    MEMORY = "memory"


RAM_MAX_ADDRESS = 0xFFF
"""Highest watchable/editable RAM address (spec `debug-control`)."""

V_REGISTER_COUNT = 16
"""Number of V-registers (V0-VF)."""


@dataclass(frozen=True, slots=True)
class WatchTarget:
    """A watched value: a V-register, the index register, or a RAM byte.

    Immutable, so watchpoints can be compared, hashed, and stored safely.
    Construct through the classmethod constructors below, which validate the
    target and reject out-of-range input with `ValueError` (design decision 3).
    """

    kind: WatchTargetKind
    index: int
    """Target index: a V-register number (0-15), always 0 for the index
    register, or the RAM address (0x000-0xFFF) for memory targets."""

    def __post_init__(self) -> None:
        # Validate even direct construction, not just the classmethod
        # constructors: bool/non-int indices and out-of-range values raise
        # ValueError here too, so an invalid target can never be stored.
        if not isinstance(self.kind, WatchTargetKind):
            msg = f"watch target kind must be a WatchTargetKind, got {self.kind!r}"
            raise ValueError(msg)
        if isinstance(self.index, bool) or not isinstance(self.index, int):
            msg = f"watch target index must be an integer, got {self.index!r}"
            raise ValueError(msg)
        if self.kind is WatchTargetKind.V_REGISTER and not 0 <= self.index < V_REGISTER_COUNT:
            msg = f"V-register index {self.index} is out of range (0-15)"
            raise ValueError(msg)
        if self.kind is WatchTargetKind.INDEX_REGISTER and self.index != 0:
            msg = f"index register target index must be 0, got {self.index}"
            raise ValueError(msg)
        if self.kind is WatchTargetKind.MEMORY and not 0 <= self.index <= RAM_MAX_ADDRESS:
            msg = f"RAM address 0x{self.index:X} is out of range (0x000-0xFFF)"
            raise ValueError(msg)

    @classmethod
    def register(cls, x: int) -> WatchTarget:
        """Watch V-register `x` (0-15)."""
        if isinstance(x, bool) or not isinstance(x, int):
            msg = f"V-register index must be an integer, got {x!r}"
            raise ValueError(msg)
        if not 0 <= x < V_REGISTER_COUNT:
            msg = f"V-register index {x} is out of range (0-15)"
            raise ValueError(msg)
        return cls(WatchTargetKind.V_REGISTER, x)

    @classmethod
    def index_register(cls) -> WatchTarget:
        """Watch the index register I."""
        return cls(WatchTargetKind.INDEX_REGISTER, 0)

    @classmethod
    def memory(cls, address: int) -> WatchTarget:
        """Watch the RAM byte at `address` (0x000-0xFFF)."""
        if isinstance(address, bool) or not isinstance(address, int):
            msg = f"RAM address must be an integer, got {address!r}"
            raise ValueError(msg)
        if not 0 <= address <= RAM_MAX_ADDRESS:
            msg = f"RAM address 0x{address:X} is out of range (0x000-0xFFF)"
            raise ValueError(msg)
        return cls(WatchTargetKind.MEMORY, address)
