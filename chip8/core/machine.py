"""CHIP-8 emulation core: machine state and the instruction executor.

The `Machine` class is the single owner of all emulated state (architecture
§5): 16 V-registers, the index register I, the program counter, a 16-level
call stack, 4 KB of RAM, delay/sound timer registers, 16 key states, the
separate 64x32 display buffer, and a seeded RNG. The GUI (Phase 3+) renders
from the read-only accessors below and issues commands; it holds no machine
state.

This module is standard-library only; it never imports a GUI toolkit
(the `js/` web UI talks to it through Pyodide).
"""

import math
import random
from collections.abc import Callable

from .debug import BlockedReason, DebugError, ExecutionState, WatchTarget, WatchTargetKind
from .rom import ROM_LOAD_ADDRESS, validate_rom

RAM_SIZE = 4096
"""Emulated RAM size in bytes (addresses 0x000-0xFFF)."""

STACK_SIZE = 16
"""Call-stack depth in levels (Cowgod §2.2)."""

DISPLAY_WIDTH = 64
"""Display width in pixels (Cowgod §2.4)."""

DISPLAY_HEIGHT = 32
"""Display height in pixels (Cowgod §2.4)."""

KEY_COUNT = 16
"""Hex keypad size (keys 0x0-0xF)."""

BASE_RATE_HZ = 700
"""Base CPU instruction rate R: instructions per virtual second (timing-speed
design decision 2). Provisional value in the architecture's "order of 1 kHz"
band; the final rate is tuned against the curated game set in Phase 3/5."""

TIMER_RATE_HZ = 60
"""Delay/sound timer tick rate in virtual hertz (Cowgod §2.5)."""

MIN_SPEED = 0.1
"""Slowest (learning) speed multiplier (timing-speed design decision 2)."""

MAX_SPEED = 100.0
"""Turbo speed ceiling (timing-speed design decision 2); confirmed by the
task 2.4 throughput measurement before it is fixed."""

MAX_REAL_DT = 0.1
"""Per-advance real-elapsed-time clamp in seconds (architecture §6): a
stalled host cannot trigger a catch-up burst."""

NS_PER_SECOND = 1_000_000_000
"""Nanoseconds per second: the virtual clock counts in integer nanoseconds
(timing-speed design decision 1)."""

FONT_ADDRESS = 0x050
"""Interpreter-area address of the classic font (design decision 6)."""

DEFAULT_RNG_SEED = 42
"""Fixed default RNG seed (design decision 8).

The value itself is arbitrary; what matters is that it is fixed, so
out-of-the-box behavior is fully deterministic. Tests always set the seed
explicitly.
"""


def _require_int(value: object, name: str) -> int:
    """Return `value` as an int, raising ValueError for bool/non-int input.

    `bool` is an `int` subclass, so without this guard `True`/`False` and
    floats silently pass range checks (e.g. a float breakpoint address is
    stored but never matches a PC). All int-typed core APIs route through
    here so bad types get the same `ValueError` as out-of-range values.
    """
    if isinstance(value, bool) or not isinstance(value, int):
        msg = f"{name} must be an integer, got {value!r}"
        raise ValueError(msg)
    return value


_WAIT_FOR_PRESS = "press"
"""Fx0A substate: execution is blocked waiting for any key to go down."""

_WAIT_FOR_RELEASE = "release"
"""Fx0A substate: a key is captured; blocked until that key is released."""

_FONT_HEX = (
    # Classic 80-byte font, Cowgod §2.4: sixteen 8x5 glyphs for 0-F, five
    # bytes per glyph, one bit per pixel, top row first.
    "F0 90 90 90 F0"  # 0
    "20 60 A0 20 20"  # 1
    "F0 10 F0 80 F0"  # 2
    "F0 10 F0 10 F0"  # 3
    "90 90 F0 10 10"  # 4
    "F0 80 F0 10 F0"  # 5
    "F0 80 F0 90 F0"  # 6
    "F0 10 20 40 40"  # 7
    "F0 90 F0 90 F0"  # 8
    "F0 90 F0 10 F0"  # 9
    "F0 90 F0 90 90"  # A
    "E0 90 E0 90 E0"  # B
    "F0 80 80 80 F0"  # C
    "E0 90 90 90 E0"  # D
    "F0 80 F0 80 F0"  # E
    "F0 80 F0 80 80"  # F
)

FONT: bytes = bytes.fromhex(_FONT_HEX)
"""The classic 80-byte CHIP-8 font (Cowgod §2.4), loaded at FONT_ADDRESS."""


class Machine:
    """The emulated CHIP-8 machine: all state in one place (architecture §5).

    State is exposed through the read-only accessors below, and commands
    (`load_rom`, `reset`, `step_one`, key events) mutate it. Execution control
    is core-owned (architecture §8): `state` reports RUNNING or PAUSED,
    `blocked_reason` reports why execution is stopped, and debug operations
    are guarded here so the GUI (Phase 3+) is a pure view plus command sender.

    Determinism note: the RNG is reseeded from the most recently set seed
    whenever machine state is cleared, so a reset machine reproduces the same
    Cxnn sequence as a freshly loaded one. The seed is configuration, not
    machine state, and survives resets (mirroring how reset keeps the debug
    configuration, architecture §8).
    """

    def __init__(self) -> None:
        self._rng_seed = DEFAULT_RNG_SEED
        self._current_rom: bytes | None = None
        # A fresh machine starts paused; auto-running a freshly loaded program
        # is a GUI policy decision (Phase 3), so the core starts from a safe
        # stop (timing-speed design decision 4).
        self._state = ExecutionState.PAUSED
        # Speed is configuration, not machine state: it survives reset and
        # ROM loading (timing-speed design decision 2).
        self._speed = 1.0
        # The sprite Y-wrap quirk is configuration, not machine state: it
        # survives reset and ROM loading (main-window revision D13). Default
        # False clips sprites at the bottom edge so the curated bundled
        # library (including Blitz) plays correctly out of the box.
        self._sprite_wrap_y = False
        # Breakpoints are debug configuration, not machine state: they
        # survive reset and ROM loading (architecture §8).
        self._breakpoints: set[int] = set()
        # Watchpoints are debug configuration, not machine state: they
        # survive reset and ROM loading (timing-speed design decision 6).
        # Ids are unique and increasing; baselines are the values watched
        # targets had when last compared (added, edited, reset, or loaded).
        self._watch_points: dict[int, WatchTarget] = {}
        self._watch_baselines: dict[int, int] = {}
        self._next_watchpoint_id = 1
        self._triggered_watchpoints: tuple[int, ...] = ()
        # Dispatch table: first opcode nibble -> group handler (design
        # decision 3). Groups absent from the table, and undefined opcode
        # combinations within a handler, are no-ops (design decision 10).
        self._group_handlers: dict[int, Callable[[int], None]] = {
            0x1: self._exec_jump,
            0x2: self._exec_call,
            0x3: self._exec_skip_equal,
            0x4: self._exec_skip_not_equal,
            0x5: self._exec_skip_registers_equal,
            0x6: self._exec_load,
            0x7: self._exec_add_constant,
            0x8: self._exec_alu,
            0x9: self._exec_skip_registers_not_equal,
            0xA: self._exec_set_index,
            0xB: self._exec_jump_v0,
            0xC: self._exec_random,
            0xD: self._exec_draw,
            0xE: self._exec_e_family,
            0xF: self._exec_f_family,
        }
        self._clear_state()

    def _clear_state(self) -> None:
        """Clear all machine state and reload the interpreter font.

        Re-seeds the RNG from the current seed so cleared machines are
        deterministic. ROM loading and reset build on this. The execution
        state is deliberately not cleared here: reset keeps the current state
        while `load_rom` forces PAUSED (timing-speed design decision 4). The
        halt reason clears here, so both reset and load_rom clear it.
        """
        self._halt_reason = BlockedReason.NONE
        # Triggered watchpoint ids are halt-adjacent state: they clear with
        # the halt reason here (reset and load_rom), and on resume.
        self._triggered_watchpoints = ()
        self._v_registers = [0] * 16
        self._i = 0
        self._pc = 0
        self._stack = [0] * STACK_SIZE
        self._sp = 0
        self._ram = bytearray(RAM_SIZE)
        self._delay_timer = 0
        self._sound_timer = 0
        self._keys = [False] * KEY_COUNT
        # Fx0A wait substate (design decision 4); None means not blocked.
        self._key_wait: str | None = None
        self._key_wait_x = 0
        self._captured_key = 0
        self._display = bytearray(DISPLAY_WIDTH * DISPLAY_HEIGHT)
        self._rng = random.Random(self._rng_seed)
        self._ram[FONT_ADDRESS : FONT_ADDRESS + len(FONT)] = FONT
        # Virtual clock state (timing-speed design decisions 1, 10). The clock
        # is machine state: reset and ROM load zero it, so the tick phase
        # relative to program start is deterministic.
        self._virtual_ns = 0
        self._slots_done = 0  # instruction slots consumed (1-based due times)
        self._ticks_done = 0  # 60 Hz timer ticks consumed
        self._last_event_ns = 0  # due time of the last processed event (ns)
        # Breakpoint resume exemption (timing-speed design decision 5): the
        # PC recorded at the last resume, and the instructions executed since.
        # Cleared with machine state; reset and load_rom invalidate it.
        self._resume_pc: int | None = None
        self._executed_since_resume = 0

    def set_rng_seed(self, seed: int) -> None:
        """Reseed the machine RNG so subsequent Cxnn draws are reproducible.

        Testability seam (architecture §6, §12; Phase 1 design decision 8).
        The seed is remembered and re-applied whenever machine state is
        cleared.
        """
        _require_int(seed, "rng seed")
        self._rng_seed = seed
        self._rng = random.Random(seed)

    def set_speed(self, multiplier: float) -> None:
        """Set the emulation speed multiplier (spec `execution-timing`).

        Non-finite or out-of-range values raise `ValueError` and leave the
        speed unchanged. Speed scales the whole machine uniformly (virtual
        clock, architecture §6) and is configuration: it survives reset and
        ROM loading (timing-speed design decision 2).
        """
        if isinstance(multiplier, bool) or not isinstance(multiplier, (int, float)):
            msg = f"speed must be a number, got {multiplier!r}"
            raise ValueError(msg)
        if not math.isfinite(multiplier):
            msg = f"speed must be a finite number, got {multiplier}"
            raise ValueError(msg)
        if not MIN_SPEED <= multiplier <= MAX_SPEED:
            msg = f"speed must be in {MIN_SPEED}..{MAX_SPEED}, got {multiplier}"
            raise ValueError(msg)
        self._speed = float(multiplier)

    @property
    def speed(self) -> float:
        """The current speed multiplier (default 1.0)."""
        return self._speed

    def set_sprite_wrap_y(self, enabled: bool) -> None:
        """Configure the sprite Y-wrap quirk (main-window revision D13).

        When disabled (default), Dxyn clips sprite rows past the bottom edge;
        when enabled, they wrap to the top edge (y mod 32). Right-edge (X)
        wrapping is unaffected. Like speed, this is configuration: it survives
        reset and ROM loading. Non-bool values raise `TypeError`.
        """
        if not isinstance(enabled, bool):
            msg = f"sprite Y-wrap quirk must be a bool, got {enabled!r}"
            raise TypeError(msg)
        self._sprite_wrap_y = enabled

    @property
    def sprite_wrap_y(self) -> bool:
        """Whether sprite rows past the bottom edge wrap (default False)."""
        return self._sprite_wrap_y

    # -- Execution control (timing-speed design decision 4) ------------------

    @property
    def state(self) -> ExecutionState:
        """RUNNING or PAUSED (spec `debug-control`: "Run and pause state")."""
        return self._state

    @property
    def blocked_reason(self) -> BlockedReason:
        """Why execution is stopped (spec `debug-control`: "Blocked reason").

        WAITING_FOR_KEY whenever the Fx0A wait substate is active — whether
        the machine is running or paused — otherwise the halt reason, which
        is NONE unless a breakpoint or watchpoint halted execution. No
        conflict arises between the two: breakpoints halt before Fx0A
        executes, and Fx0A completion clears the wait before any watchpoint
        fires (timing-speed design decision 4).
        """
        if self._key_wait is not None:
            return BlockedReason.WAITING_FOR_KEY
        return self._halt_reason

    def pause(self) -> None:
        """Pause execution; idempotent (spec `debug-control`).

        Truncates the virtual clock to the last processed event, so resuming
        never catches up on time beyond the pause point (timing-speed design
        decision 7).
        """
        self._state = ExecutionState.PAUSED
        self._truncate_clock()

    def resume(self) -> None:
        """Resume execution from where it stopped; idempotent.

        Clears any halt reason so execution continues (timing-speed design
        decision 4). Run resumes from the halted PC (architecture §7). The
        PC at resume is recorded for the breakpoint exemption (design
        decision 5).
        """
        self._state = ExecutionState.RUNNING
        self._halt_reason = BlockedReason.NONE
        self._triggered_watchpoints = ()
        self._resume_pc = self._pc
        self._executed_since_resume = 0

    def _halt(self, reason: BlockedReason) -> None:
        """Auto-pause with a halt reason and discard the rest of the advance.

        The virtual clock is truncated to the last processed event, so a
        later resume starts from the halt rather than replaying discarded
        budget (timing-speed design decision 7).
        """
        self._state = ExecutionState.PAUSED
        self._halt_reason = reason
        self._truncate_clock()

    # -- Virtual clock (timing-speed design decisions 1, 7; architecture §6) --

    def advance(self, real_dt: float) -> int:
        """Advance the machine by `real_dt` seconds of real time.

        Returns the number of instructions executed. Real time is clamped to
        `MAX_REAL_DT`, scaled by the speed multiplier, and added to the
        integer-nanosecond virtual clock; due instruction slots and 60 Hz
        timer ticks are then processed in exact virtual-time order (ties go
        to the tick), so CPU and timers share one clock and speed scales both
        uniformly (architecture §6). Paused machines accumulate nothing and
        execute nothing (spec `execution-timing`: "Time does not pass while
        paused"). A negative or non-finite `real_dt` raises `ValueError`
        and changes nothing.
        """
        if isinstance(real_dt, bool) or not isinstance(real_dt, (int, float)):
            msg = f"real elapsed time must be a number, got {real_dt!r}"
            raise ValueError(msg)
        if not math.isfinite(real_dt):
            msg = f"real elapsed time must be finite, got {real_dt}"
            raise ValueError(msg)
        if real_dt < 0:
            msg = f"real elapsed time must not be negative, got {real_dt}"
            raise ValueError(msg)
        if self._state is not ExecutionState.RUNNING:
            return 0  # Time does not pass while paused.
        clamped = min(real_dt, MAX_REAL_DT)
        self._virtual_ns += round(clamped * self._speed * NS_PER_SECOND)
        return self._run_clock()

    def _run_clock(self) -> int:
        """Process due instruction slots and timer ticks until neither is due.

        Instruction slot k (1-based) is due at k/BASE_RATE_HZ seconds and
        timer tick j at j/TIMER_RATE_HZ seconds; the two schedules are
        compared exactly by cross-multiplying integers, with ties going to
        the tick first. While Fx0A blocks the machine, due instruction slots
        are consumed without executing and are not banked, while ticks
        proceed (timing-speed design decision 7). Returns the number of
        instructions executed (timing-speed design decision 9).
        """
        executed = 0
        while True:
            next_slot = self._slots_done + 1
            next_tick = self._ticks_done + 1
            slot_due = next_slot * NS_PER_SECOND <= self._virtual_ns * BASE_RATE_HZ
            tick_due = next_tick * NS_PER_SECOND <= self._virtual_ns * TIMER_RATE_HZ
            if not slot_due and not tick_due:
                return executed
            if tick_due and (not slot_due or next_tick * BASE_RATE_HZ <= next_slot * TIMER_RATE_HZ):
                self._ticks_done = next_tick
                self._last_event_ns = (next_tick * NS_PER_SECOND) // TIMER_RATE_HZ
                self._decrement_timers()
            elif self._key_wait is not None:
                # Fx0A block: the slot is consumed without executing and is
                # not banked (timing-speed design decision 7). Breakpoints are
                # not checked while blocked: a breakpoint halts before Fx0A
                # executes, and completing the wait moves the PC past it.
                self._slots_done = next_slot
                self._last_event_ns = (next_slot * NS_PER_SECOND) // BASE_RATE_HZ
            elif self._pc in self._breakpoints and not self._breakpoint_exempt():
                # Halt before fetching the instruction at a breakpoint
                # (timing-speed design decision 5); the advance ends here.
                self._halt(BlockedReason.BREAKPOINT)
                return executed
            else:
                self._slots_done = next_slot
                self._last_event_ns = (next_slot * NS_PER_SECOND) // BASE_RATE_HZ
                self._execute(self._fetch())
                self._executed_since_resume += 1
                executed += 1
                if self._evaluate_watchpoints():
                    return executed  # WATCHPOINT halt: the advance ends here.

    def _decrement_timers(self) -> None:
        """Decrement the delay and sound timers by one, stopping at zero."""
        if self._delay_timer > 0:
            self._delay_timer -= 1
        if self._sound_timer > 0:
            self._sound_timer -= 1

    def _truncate_clock(self) -> None:
        """Discard virtual time beyond the last processed event.

        Used on pause and on debug halts, so a later resume starts from the
        stop point rather than replaying the discarded budget (timing-speed
        design decision 7).
        """
        self._virtual_ns = self._last_event_ns

    def _breakpoint_exempt(self) -> bool:
        """True while the resume exemption lets the halted address execute.

        The exemption applies only while the PC still equals the address
        resumed at and no instruction has executed since the resume (timing-
        speed design decision 5). A breakpoint reached again later — for
        example, in a loop — halts normally.
        """
        return (
            self._resume_pc is not None
            and self._pc == self._resume_pc
            and self._executed_since_resume == 0
        )

    # -- Breakpoints (timing-speed design decision 5; spec: debug-control) ----

    def add_breakpoint(self, address: int) -> None:
        """Add `address` to the breakpoint set; duplicates are no-ops.

        Addresses outside 0x000-0xFFF raise `ValueError`. Breakpoints are
        debug configuration and survive reset and ROM loading.
        """
        self._check_address(address)
        self._breakpoints.add(address)

    def remove_breakpoint(self, address: int) -> None:
        """Remove `address` from the breakpoint set; absent addresses are no-ops.

        Addresses outside 0x000-0xFFF raise `ValueError`.
        """
        self._check_address(address)
        self._breakpoints.discard(address)

    @property
    def breakpoints(self) -> frozenset[int]:
        """Snapshot copy of the breakpoint addresses."""
        return frozenset(self._breakpoints)

    def _check_address(self, address: int) -> None:
        """Raise ValueError unless `address` is in 0x000-0xFFF."""
        _require_int(address, "RAM address")
        if not 0 <= address < RAM_SIZE:
            msg = f"RAM address 0x{address:X} is out of range (0x000-0xFFF)"
            raise ValueError(msg)

    # -- Guarded edits (timing-speed design decision 8; spec: debug-control) ----

    def _require_paused(self) -> None:
        """Raise DebugError unless the machine is paused (edits only while paused)."""
        if self._state is not ExecutionState.PAUSED:
            msg = "edits are only allowed while the machine is paused"
            raise DebugError(msg)

    def set_register(self, index: int, value: int) -> None:
        """Set V-register `index` (V0-VF) to `value` (0-255) while paused.

        Each edit first checks the paused guard (DebugError if RUNNING), then
        validates ranges (ValueError), then writes; the state is unchanged on
        any error (design decision 8).
        """
        self._require_paused()
        _require_int(index, "V-register index")
        _require_int(value, "register value")
        if not 0 <= index < KEY_COUNT:
            msg = f"V-register index {index} is out of range (0-15)"
            raise ValueError(msg)
        if not 0 <= value <= 0xFF:
            msg = f"register value {value} is out of range (0-255)"
            raise ValueError(msg)
        self._v_registers[index] = value
        # Edits refresh watch baselines silently — they never fire
        # (timing-speed design decision 6; spec: "Watchpoint baselines").
        self._refresh_watch_baselines()

    def set_index(self, value: int) -> None:
        """Set the index register I while paused; I is 16-bit (0x0000-0xFFFF).

        Values outside that range raise ValueError (design decision 8).
        """
        self._require_paused()
        _require_int(value, "index value")
        if not 0 <= value <= 0xFFFF:
            msg = f"index value 0x{value:X} is out of range (0x0000-0xFFFF)"
            raise ValueError(msg)
        self._i = value
        # Edits refresh watch baselines silently — they never fire
        # (timing-speed design decision 6; spec: "Watchpoint baselines").
        self._refresh_watch_baselines()

    def set_pc(self, address: int) -> None:
        """Redirect the program counter while paused (0x000-0xFFF only).

        The next instruction executed is the one at `address` (spec scenario:
        stepping after a PC edit executes the instruction at A). Editing the
        PC while the Fx0A wait is active cancels the wait, so execution
        continues from the new PC rather than completing an instruction the
        user navigated away from (design decision 8).
        """
        self._require_paused()
        self._check_address(address)
        self._pc = address
        if self._key_wait is not None:
            self._key_wait = None
            self._key_wait_x = 0
            self._captured_key = 0

    def set_delay_timer(self, value: int) -> None:
        """Set the delay timer while paused; values 0-255 only."""
        self._require_paused()
        _require_int(value, "timer value")
        if not 0 <= value <= 0xFF:
            msg = f"timer value {value} is out of range (0-255)"
            raise ValueError(msg)
        self._delay_timer = value

    def set_sound_timer(self, value: int) -> None:
        """Set the sound timer while paused; values 0-255 only."""
        self._require_paused()
        _require_int(value, "timer value")
        if not 0 <= value <= 0xFF:
            msg = f"timer value {value} is out of range (0-255)"
            raise ValueError(msg)
        self._sound_timer = value

    def set_memory(self, address: int, value: int) -> None:
        """Write one RAM byte while paused (address 0x000-0xFFF, value 0-255).

        Any RAM byte is editable, including the interpreter area (needed for
        the keypad test's 0x1FF selector; legitimate for learners, design
        decision 8).
        """
        self._require_paused()
        self._check_address(address)
        _require_int(value, "value")
        if not 0 <= value <= 0xFF:
            msg = f"value {value} is out of range (0-255)"
            raise ValueError(msg)
        self._ram[address] = value
        # Edits refresh watch baselines silently — they never fire
        # (timing-speed design decision 6; spec: "Watchpoint baselines").
        self._refresh_watch_baselines()

    # -- Watchpoints (timing-speed design decision 6; spec: debug-control) ----

    def add_watchpoint(self, target: WatchTarget) -> int:
        """Add a watchpoint on `target`; returns its unique, increasing id.

        The target is validated by its `WatchTarget` constructor (out-of-range
        V-register or RAM addresses raise `ValueError`). A baseline equal to
        the target's current value is captured now. Watchpoints are debug
        configuration and survive reset and ROM loading.
        """
        watch_id = self._next_watchpoint_id
        self._next_watchpoint_id += 1
        self._watch_points[watch_id] = target
        self._watch_baselines[watch_id] = self._read_watch_target(target)
        return watch_id

    def remove_watchpoint(self, watch_id: int) -> None:
        """Remove the watchpoint `watch_id`; unknown ids raise ValueError."""
        if watch_id not in self._watch_points:
            msg = f"unknown watchpoint id {watch_id}"
            raise ValueError(msg)
        del self._watch_points[watch_id]
        del self._watch_baselines[watch_id]

    def _read_watch_target(self, target: WatchTarget) -> int:
        """The current value of a watch target (V-register, I, or RAM byte)."""
        if target.kind is WatchTargetKind.V_REGISTER:
            return self._v_registers[target.index]
        if target.kind is WatchTargetKind.INDEX_REGISTER:
            return self._i
        return self._ram[target.index]  # MEMORY: index is the RAM address

    def _evaluate_watchpoints(self) -> bool:
        """Compare watched values against baselines; halt on any change.

        Called after every executed instruction (run loop and `step_one`) and
        after Fx0A completion in `release_key`. Changed ids are collected into
        `triggered_watchpoints` and their baselines refresh to the current
        values; if anything changed, the machine pauses with WATCHPOINT and
        the rest of the advance is discarded (design decisions 6, 7). With no
        watchpoints this is a single empty-collection test, keeping the hot
        path cheap. Returns True if a watchpoint changed and the machine
        halted.
        """
        if not self._watch_points:
            return False
        changed: list[int] = []
        for watch_id, target in self._watch_points.items():
            current = self._read_watch_target(target)
            if current != self._watch_baselines[watch_id]:
                changed.append(watch_id)
                self._watch_baselines[watch_id] = current
        self._triggered_watchpoints = tuple(changed)
        if changed:
            self._halt(BlockedReason.WATCHPOINT)
            return True
        return False

    def _refresh_watch_baselines(self) -> None:
        """Refresh every watch baseline to the current value without firing.

        Used after edits, reset, and ROM load, so user changes and program
        reloads never trigger watchpoints (design decision 6).
        """
        for watch_id, target in self._watch_points.items():
            self._watch_baselines[watch_id] = self._read_watch_target(target)

    @property
    def watchpoints(self) -> dict[int, WatchTarget]:
        """Snapshot copy of the watchpoint id -> target mapping."""
        return dict(self._watch_points)

    @property
    def triggered_watchpoints(self) -> tuple[int, ...]:
        """Watchpoint ids changed by the most recent evaluation (decision 9).

        Non-empty only between a WATCHPOINT halt and the next resume or
        evaluation; cleared with the halt reason on reset and ROM load.
        """
        return self._triggered_watchpoints

    # -- Execution primitive (Phase 1 design decisions 2, 3, 10) -------------

    def step_one(self) -> None:
        """Execute exactly one instruction: the debugger's step-into.

        Permitted only while PAUSED (spec `debug-control`: "Step-into");
        stepping while RUNNING raises `DebugError` and executes nothing.
        Fetches the 2 bytes at PC, advances PC past them, then runs the
        instruction, which may overwrite the PC (jumps, calls, returns).
        Timers do not tick during manual steps (architecture §6). Breakpoints
        are never checked here: the user explicitly asked to execute the
        instruction at PC (timing-speed design decision 5). Any halt reason
        is cleared before executing. While Fx0A is blocked the machine
        executes nothing: the PC stays frozen at the Fx0A instruction until
        the key sequence completes (Phase 1 design decision 4).
        """
        if self._state is not ExecutionState.PAUSED:
            msg = "step is only allowed while the machine is paused"
            raise DebugError(msg)
        self._halt_reason = BlockedReason.NONE
        if self._key_wait is not None:
            return  # Fx0A block: execution remains halted
        self._execute(self._fetch())
        # A watched value changed by the step still reports WATCHPOINT and
        # triggered ids while the machine stays PAUSED (design decision 6).
        self._evaluate_watchpoints()

    def _fetch(self) -> int:
        """Read the 2-byte instruction at PC and advance PC past it."""
        pc = self._pc
        instruction = (self._ram[pc] << 8) | self._ram[(pc + 1) & 0xFFF]
        self._pc = (pc + 2) & 0xFFF
        return instruction

    def _execute(self, opcode: int) -> None:
        """Decode and execute one fetched instruction (design decision 3).

        The 0-family special cases (00E0, 00EE, 0nnn) are handled first; the
        remaining opcodes dispatch through `_group_handlers`, one handler per
        group. All operand reads happen before any result or flag write, so
        instructions that use VF as an operand behave correctly. Opcode
        combinations outside the table, and undefined combinations within a
        handler, are no-ops (design decision 10).
        """
        first = opcode >> 12
        if first == 0x0:
            self._exec_zero_family(opcode)
            return
        handler = self._group_handlers.get(first)
        if handler is not None:
            handler(opcode)

    def _exec_zero_family(self, opcode: int) -> None:
        """Execute the 0-family: 00E0 (CLS), 00EE (RET), 0nnn (SYS, no-op)."""
        if opcode == 0x00E0:
            self._display = bytearray(DISPLAY_WIDTH * DISPLAY_HEIGHT)
        elif opcode == 0x00EE:
            self._sp = (self._sp - 1) & 0xF
            self._pc = self._stack[self._sp]
        # Any other 0nnn (SYS) is a no-op skip: Cowgod §3.1 says modern
        # interpreters ignore it; the fetch already advanced the PC by 2.

    def _exec_jump(self, opcode: int) -> None:
        """1nnn: JP nnn."""
        self._pc = opcode & 0xFFF

    def _exec_call(self, opcode: int) -> None:
        """2nnn: CALL nnn — push the return address, then jump.

        The fetch already advanced the PC past the call, so `self._pc` is the
        return address (design decision 5). SP wraps mod 16 on overflow.
        """
        self._push_stack(self._pc)
        self._pc = opcode & 0xFFF

    def _exec_jump_v0(self, opcode: int) -> None:
        """Bnnn: JP to nnn + V0, masked to 12 bits (architecture §16)."""
        self._pc = ((opcode & 0xFFF) + self._v_registers[0]) & 0xFFF

    def _exec_skip_equal(self, opcode: int) -> None:
        """3xkk: skip the next instruction if Vx == kk."""
        x = (opcode >> 8) & 0xF
        if self._v_registers[x] == (opcode & 0xFF):
            self._pc = (self._pc + 2) & 0xFFF

    def _exec_skip_not_equal(self, opcode: int) -> None:
        """4xkk: skip the next instruction if Vx != kk."""
        x = (opcode >> 8) & 0xF
        if self._v_registers[x] != (opcode & 0xFF):
            self._pc = (self._pc + 2) & 0xFFF

    def _exec_skip_registers_equal(self, opcode: int) -> None:
        """5xy0: skip the next instruction if Vx == Vy.

        Only 5xy0 is defined; other 5xy_ combinations are no-ops
        (design decision 10).
        """
        if opcode & 0xF != 0x0:
            return
        x = (opcode >> 8) & 0xF
        y = (opcode >> 4) & 0xF
        if self._v_registers[x] == self._v_registers[y]:
            self._pc = (self._pc + 2) & 0xFFF

    def _exec_load(self, opcode: int) -> None:
        """6xkk: Vx = kk."""
        self._v_registers[(opcode >> 8) & 0xF] = opcode & 0xFF

    def _exec_add_constant(self, opcode: int) -> None:
        """7xkk: Vx = (Vx + kk) & 0xFF. VF is untouched (Cowgod §3.1)."""
        x = (opcode >> 8) & 0xF
        self._v_registers[x] = (self._v_registers[x] + (opcode & 0xFF)) & 0xFF

    def _exec_alu(self, opcode: int) -> None:
        """8xy_: arithmetic and logic; the low nibble selects the operation.

        Both operands are read into locals before any write, so VF can
        safely serve as a vX/vY source (design decision 3 — the flags test
        checks exactly this). The result is written before the flag, so
        when VX is VF the flag keeps its documented meaning (carry/shift
        bit); Cowgod is silent on that collision (builder decision).
        Undefined combinations (8xyF) are no-ops (design decision 10).
        """
        x = (opcode >> 8) & 0xF
        y = (opcode >> 4) & 0xF
        n = opcode & 0xF
        vx = self._v_registers[x]
        vy = self._v_registers[y]

        if n == 0x0:  # Vx = Vy
            self._v_registers[x] = vy
        elif n == 0x1:  # Vx |= Vy
            self._v_registers[x] = vx | vy
        elif n == 0x2:  # Vx &= Vy
            self._v_registers[x] = vx & vy
        elif n == 0x3:  # Vx ^= Vy
            self._v_registers[x] = vx ^ vy
        elif n == 0x4:  # Vx += Vy; VF = carry
            total = vx + vy
            self._v_registers[x] = total & 0xFF
            self._v_registers[0xF] = 1 if total > 0xFF else 0
        elif n == 0x5:  # Vx -= Vy; VF = not borrow
            self._v_registers[x] = (vx - vy) & 0xFF
            self._v_registers[0xF] = 1 if vx >= vy else 0
        elif n == 0x6:  # Vx >>= 1; VF = shifted-out LSB
            self._v_registers[x] = vx >> 1
            self._v_registers[0xF] = vx & 0x1
        elif n == 0x7:  # Vx = Vy - Vx; VF = not borrow
            self._v_registers[x] = (vy - vx) & 0xFF
            self._v_registers[0xF] = 1 if vy >= vx else 0
        elif n == 0xE:  # Vx <<= 1; VF = shifted-out MSB
            self._v_registers[x] = (vx << 1) & 0xFF
            self._v_registers[0xF] = (vx >> 7) & 0x1

    def _exec_skip_registers_not_equal(self, opcode: int) -> None:
        """9xy0: skip the next instruction if Vx != Vy.

        Only 9xy0 is defined; other 9xy_ combinations are no-ops
        (design decision 10).
        """
        if opcode & 0xF != 0x0:
            return
        x = (opcode >> 8) & 0xF
        y = (opcode >> 4) & 0xF
        if self._v_registers[x] != self._v_registers[y]:
            self._pc = (self._pc + 2) & 0xFFF

    def _exec_set_index(self, opcode: int) -> None:
        """Annn: I = nnn."""
        self._i = opcode & 0xFFF

    def _exec_random(self, opcode: int) -> None:
        """Cxnn: Vx = a seeded random byte AND kk (design decision 8).

        The generator is `random.Random`, reseeded by `set_rng_seed` and by
        every state clear, so runs are reproducible.
        """
        x = (opcode >> 8) & 0xF
        self._v_registers[x] = self._rng.getrandbits(8) & (opcode & 0xFF)

    def _exec_draw(self, opcode: int) -> None:
        """Dxyn: XOR an n-byte sprite from I onto the display at (Vx, Vy).

        Sprite bytes are read from memory at I, masked mod 4096 (design
        decision 6). Right-edge (X) pixels always wrap; bottom-edge (Y)
        pixels wrap only when the sprite Y-wrap quirk is enabled and are
        clipped by default (main-window revision D13; spec
        `core-emulation`: "Draw and display semantics"). VF is set to 1 iff
        the draw erased at least one pixel. Both coordinates are read before
        the display is touched, so VF can safely serve as a coordinate
        register (design decision 3).
        """
        x = (opcode >> 8) & 0xF
        y = (opcode >> 4) & 0xF
        n = opcode & 0xF
        sprite_x = self._v_registers[x]
        sprite_y = self._v_registers[y]
        wrap_y = self._sprite_wrap_y

        erased = False
        for row in range(n):
            byte = self._ram[(self._i + row) & 0xFFF]
            row_y = sprite_y + row
            if wrap_y:
                py = row_y % DISPLAY_HEIGHT
            elif row_y >= DISPLAY_HEIGHT:
                continue
            else:
                py = row_y
            for col in range(8):
                if (byte >> (7 - col)) & 1:
                    px = (sprite_x + col) % DISPLAY_WIDTH
                    index = py * DISPLAY_WIDTH + px
                    if self._display[index]:
                        erased = True
                    self._display[index] ^= 1
        self._v_registers[0xF] = 1 if erased else 0

    def _exec_e_family(self, opcode: int) -> None:
        """Ex_: keyboard skip opcodes.

        Only Ex9E and ExA1 are defined; other Ex_ combinations are no-ops
        (design decision 10). The key is named by Vx & 0xF.
        """
        x = (opcode >> 8) & 0xF
        kk = opcode & 0xFF
        key_down = self._keys[self._v_registers[x] & 0xF]
        skip = (kk == 0x9E and key_down) or (kk == 0xA1 and not key_down)
        if skip:
            self._pc = (self._pc + 2) & 0xFFF

    def _exec_f_family(self, opcode: int) -> None:
        """Fx_: timers, keyboard block, index, font, BCD, block memory.

        Dispatch is on the low byte; combinations outside the defined set
        are no-ops (design decision 10). Memory addresses derived from I
        are masked mod 4096 (design decision 6). Fx0A blocks execution
        until a key is pressed and released (design decision 4).
        """
        x = (opcode >> 8) & 0xF
        kk = opcode & 0xFF
        vx = self._v_registers[x]

        if kk == 0x07:  # Vx = delay timer (decrements at 60 Hz under the clock)
            self._v_registers[x] = self._delay_timer
        elif kk == 0x0A:  # Fx0A: block until a key is pressed and released
            # The fetch advanced PC past Fx0A; roll it back so the PC stays
            # frozen at the instruction until the key sequence completes.
            self._pc = (self._pc - 2) & 0xFFF
            self._key_wait_x = x
            down = self._lowest_down_key()
            if down is None:
                self._key_wait = _WAIT_FOR_PRESS
            else:
                # A key already down is captured immediately (VIP scan).
                self._captured_key = down
                self._key_wait = _WAIT_FOR_RELEASE
        elif kk == 0x15:  # delay timer = Vx
            self._delay_timer = vx
        elif kk == 0x18:  # sound timer = Vx
            self._sound_timer = vx
        elif kk == 0x1E:  # I = I + Vx; plain 16-bit sum (wraps mod 0x10000)
            self._i = (self._i + vx) & 0xFFFF
        elif kk == 0x29:  # I = font glyph address for the digit Vx & 0xF
            self._i = FONT_ADDRESS + 5 * (vx & 0xF)
        elif kk == 0x33:  # BCD of Vx stored at I, I+1, I+2
            hundreds, remainder = divmod(vx, 100)
            tens, ones = divmod(remainder, 10)
            self._ram[self._i & 0xFFF] = hundreds
            self._ram[(self._i + 1) & 0xFFF] = tens
            self._ram[(self._i + 2) & 0xFFF] = ones
        elif kk == 0x55:  # store V0..Vx at I..I+x; I unchanged
            for index in range(x + 1):
                self._ram[(self._i + index) & 0xFFF] = self._v_registers[index]
        elif kk == 0x65:  # load V0..Vx from I..I+x; I unchanged
            for index in range(x + 1):
                self._v_registers[index] = self._ram[(self._i + index) & 0xFFF]

    def _push_stack(self, value: int) -> None:
        """Push a return address; SP wraps mod 16 on overflow (design decision 5)."""
        self._stack[self._sp] = value
        self._sp = (self._sp + 1) & 0xF

    # -- ROM loading and reset (design decision 7; requirements §5.1, §5.2) --

    def load_rom(self, data: bytes) -> None:
        """Validate `data` and load it as the machine's program.

        Validation happens first: an invalid ROM raises `RomError` and leaves
        all machine state unchanged. On success the state is cleared, the ROM
        is copied to `ROM_LOAD_ADDRESS` (0x200), it becomes the current ROM
        that `reset()` reloads, and the machine starts PAUSED (timing-speed
        design decision 4 — auto-running a loaded program is GUI policy).
        """
        # Convert before mutating state so a bad type cannot leave a
        # half-cleared machine. The JS bridge passes a Pyodide JsProxy
        # (Uint8Array), not a Python bytes object, so accept anything
        # bytes()-convertible with a length; scalars and text are rejected.
        if isinstance(data, (bytes, bytearray, memoryview)):
            rom_bytes = bytes(data)
        elif isinstance(data, (str, int, float, bool)) or not hasattr(data, "__len__"):
            msg = f"ROM data must be bytes, got {type(data).__name__}"
            raise TypeError(msg)
        else:
            try:
                rom_bytes = bytes(data)
            except (TypeError, ValueError) as exc:
                msg = f"ROM data must be bytes, got {type(data).__name__}"
                raise TypeError(msg) from exc
        validate_rom(rom_bytes)
        self._clear_state()
        self._state = ExecutionState.PAUSED
        self._current_rom = rom_bytes
        self._install_current_rom()
        # Watch baselines refresh from the new state without firing
        # (design decision 6; spec: "Watchpoints survive reset").
        self._refresh_watch_baselines()

    def reset(self) -> None:
        """Clear machine state and reload the current ROM (requirements §5.1).

        With no ROM loaded the machine stays in a cleared state. The
        execution state is kept: a running game reset keeps running, and a
        debugging session stays paused at 0x200 (spec `debug-control`).
        Debug configuration (breakpoints, watchpoints, speed — timing-speed
        change) is not machine state and survives reset (architecture §8);
        the current ROM and the RNG seed likewise survive.
        """
        self._clear_state()
        self._install_current_rom()
        # Watch baselines refresh from the reset state without firing
        # (design decision 6; spec: "Watchpoints survive reset").
        self._refresh_watch_baselines()

    def _install_current_rom(self) -> None:
        """Copy the current ROM to the load address and start the PC there."""
        if self._current_rom is not None:
            rom = self._current_rom
            self._ram[ROM_LOAD_ADDRESS : ROM_LOAD_ADDRESS + len(rom)] = rom
            self._pc = ROM_LOAD_ADDRESS

    # -- Keypad commands (spec: keyboard input semantics; design decision 4) --

    def press_key(self, key: int) -> None:
        """Press keypad key `key` (0-15).

        Key states change only through press/release commands. While Fx0A
        waits for a press, the lowest-numbered down key is captured and the
        machine starts waiting for that key's release (design decision 4).
        """
        self._check_key(key)
        self._keys[key] = True
        if self._key_wait == _WAIT_FOR_PRESS:
            down = self._lowest_down_key()
            if down is not None:
                self._captured_key = down
                self._key_wait = _WAIT_FOR_RELEASE

    def release_key(self, key: int) -> None:
        """Release keypad key `key` (0-15).

        Releasing the key captured by a blocked Fx0A resumes execution: the
        key value is stored in the blocked instruction's Vx and the PC
        advances past Fx0A. Releasing any other key leaves the machine
        blocked (design decision 4).
        """
        self._check_key(key)
        self._keys[key] = False
        if self._key_wait == _WAIT_FOR_RELEASE and key == self._captured_key:
            self._v_registers[self._key_wait_x] = self._captured_key
            self._pc = (self._pc + 2) & 0xFFF  # advance past Fx0A
            self._key_wait = None
            # Fx0A completion counts as a change: the wait is already
            # cleared, so a fired watchpoint reports WATCHPOINT rather than
            # WAITING_FOR_KEY (design decisions 4, 6).
            self._evaluate_watchpoints()

    def _check_key(self, key: int) -> None:
        """Raise ValueError unless `key` is a valid keypad index."""
        _require_int(key, "key")
        if not 0 <= key < KEY_COUNT:
            raise ValueError(f"key must be in 0..{KEY_COUNT - 1}, got {key}")

    def _lowest_down_key(self) -> int | None:
        """The lowest-numbered down key in scan order 0x0-0xF, or None."""
        for key in range(KEY_COUNT):
            if self._keys[key]:
                return key
        return None

    # -- Read-only state accessors (architecture §5) ------------------------

    @property
    def v_registers(self) -> tuple[int, ...]:
        """Snapshot copy of the 16 V-registers (V0-V15)."""
        return tuple(self._v_registers)

    @property
    def i(self) -> int:
        """The index register I."""
        return self._i

    @property
    def pc(self) -> int:
        """The program counter."""
        return self._pc

    @property
    def stack(self) -> tuple[int, ...]:
        """Snapshot copy of the 16 stack levels."""
        return tuple(self._stack)

    @property
    def sp(self) -> int:
        """Stack pointer: index of the next free slot, 0-15 (design decision 5)."""
        return self._sp

    @property
    def delay_timer(self) -> int:
        """The delay timer register."""
        return self._delay_timer

    @property
    def sound_timer(self) -> int:
        """The sound timer register."""
        return self._sound_timer

    @property
    def keys(self) -> tuple[bool, ...]:
        """Snapshot copy of the 16 key states (True = key down)."""
        return tuple(self._keys)

    @property
    def display(self) -> bytes:
        """Snapshot copy of the 64x32 display buffer, row-major.

        Pixel (x, y) sits at index ``y * DISPLAY_WIDTH + x``; values are 0
        or 1. Kept separate from the 4 KB RAM (architecture §5; Cowgod §2.4).
        """
        return bytes(self._display)

    def memory_read(self, address: int) -> int:
        """Read one RAM byte; raises ValueError for out-of-range addresses."""
        _require_int(address, "RAM address")
        if not 0 <= address < RAM_SIZE:
            msg = f"RAM address 0x{address:X} is out of range (0x000-0xFFF)"
            raise ValueError(msg)
        return self._ram[address]

    def memory_range(self, start: int, length: int) -> bytes:
        """Read `length` consecutive RAM bytes starting at `start`.

        Raises ValueError if the range falls outside 0x000-0xFFF.
        """
        _require_int(start, "RAM range start")
        _require_int(length, "RAM range length")
        if length < 0 or start < 0 or start + length > RAM_SIZE:
            msg = f"invalid RAM range: start=0x{start:X}, length={length}"
            raise ValueError(msg)
        return bytes(self._ram[start : start + length])
