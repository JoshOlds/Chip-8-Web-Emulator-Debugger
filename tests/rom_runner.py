"""Headless ROM regression helpers (task 5.1; design decision 12; D11).

Test-only infrastructure for the layer-2 ROM regressions: run a loaded
machine headlessly under an instruction cap, serialize the display
deterministically for SHA-256 goldens, and render ASCII art for visual
inspection against the test suite's published expected results.

The cap bounds every run: machines that idle or loop after finishing (the
splash/IBM logos loop endlessly; Corax+ and flags settle on a final screen)
are handled by the cap and by the stability window, never by unbounded
execution.

Phase 2 adds the clocked runner (`run_clocked`, timing-speed design
decision 11): the same regressions driven by the virtual clock in fixed
1/60 s frames instead of manual steps, with optional scripted key events.
"""

import hashlib
import math
from collections.abc import Sequence
from pathlib import Path

from chip8.core.debug import ExecutionState
from chip8.core.machine import DISPLAY_HEIGHT, DISPLAY_WIDTH, Machine

REPO_ROOT = Path(__file__).resolve().parent.parent
ROMS_DIR = REPO_ROOT / "roms"

# Defaults resolved against actual ROM behavior in tasks 5.2-5.4; every run
# is bounded, so nothing can hang.
DEFAULT_MAX_INSTRUCTIONS = 100_000
DEFAULT_STABLE_WINDOW = 1_000

# Clocked runner defaults (timing-speed design decision 11). Each frame
# advances 1/60 s of virtual time, mimicking the default GUI tick. The
# stability window is 90 frames (1.5 s): Phase 1 verified Corax+ and flags
# idle within 1000 instructions of their last display change, and 1000
# instructions at 700 Hz is ~86 frames, so 90 keeps that guarantee under
# the clock. The cap is ~12x the observed settling points (Corax+ ~140
# frames, flags ~170), so every regression run converges well inside it.
DEFAULT_FRAME_DT = 1 / 60
DEFAULT_MAX_FRAMES = 2_000
DEFAULT_STABLE_FRAMES = 90

# Absorbs binary float error so event times at exact frame multiples
# (e.g. 0.5 s at 1/60 s frames) land on the intended frame.
_EVENT_FRAME_EPSILON = 1e-9

KeyScript = Sequence[tuple[float, int, str]]
"""Scripted key events: (virtual time in seconds, key index, action).

Action is "press" or "release". An event at virtual time t is applied at
the first frame boundary at or after t, never early.
"""


def load_rom_file(name: str) -> Machine:
    """Load a vendored test ROM from `roms/` into a fresh machine."""
    data = (ROMS_DIR / name).read_bytes()
    machine = Machine()
    machine.load_rom(data)
    return machine


def display_bytes(machine: Machine) -> bytes:
    """Deterministic serialization of the display buffer (row-major)."""
    return bytes(machine.display)


def display_hash(machine: Machine) -> str:
    """SHA-256 hex digest of the serialized display buffer."""
    return hashlib.sha256(display_bytes(machine)).hexdigest()


def display_ascii(machine: Machine) -> str:
    """ASCII-art dump of the display: '#' = on, '.' = off, one row per line."""
    pixels = machine.display
    rows = [
        "".join("#" if pixels[y * DISPLAY_WIDTH + x] else "." for x in range(DISPLAY_WIDTH))
        for y in range(DISPLAY_HEIGHT)
    ]
    return "\n".join(rows)


def run_capped(machine: Machine, max_instructions: int = DEFAULT_MAX_INSTRUCTIONS) -> int:
    """Execute at most `max_instructions` instructions and return the count."""
    executed = 0
    while executed < max_instructions:
        machine.step_one()
        executed += 1
    return executed


def run_until_stable(
    machine: Machine,
    max_instructions: int = DEFAULT_MAX_INSTRUCTIONS,
    stable_window: int = DEFAULT_STABLE_WINDOW,
) -> int:
    """Run until the display hash is unchanged for `stable_window` consecutive
    instructions, or the cap is reached; return the count run.

    Corax+ and flags settle on a final screen and then idle; a display that
    stops changing across the window means the test has finished.
    """
    last_hash = display_hash(machine)
    unchanged = 0
    executed = 0
    while executed < max_instructions:
        machine.step_one()
        executed += 1
        current = display_hash(machine)
        if current == last_hash:
            unchanged += 1
            if unchanged >= stable_window:
                break
        else:
            last_hash = current
            unchanged = 0
    return executed


def run_clocked(
    machine: Machine,
    *,
    frame_dt: float = DEFAULT_FRAME_DT,
    max_frames: int = DEFAULT_MAX_FRAMES,
    stable_frames: int = DEFAULT_STABLE_FRAMES,
    key_script: KeyScript = (),
) -> int:
    """Resume and advance in fixed frames until the display settles or the cap.

    Clocked ROM regression (timing-speed design decision 11): each frame
    advances `frame_dt` seconds of virtual time (default 1/60 s, mimicking
    the GUI tick) at the machine's current speed. The run ends when the
    display hash is unchanged for `stable_frames` consecutive frames with no
    scripted events left, when a debug halt pauses the machine, or when
    `max_frames` is reached. Returns the number of frames advanced.

    Scripted key events are `(time_s, key, action)` tuples with action
    "press" or "release" (see `KeyScript`). An event at virtual time t is
    applied at the first frame boundary at or after t, never early; applying
    an event restarts the stability count, so a release that completes a
    blocked Fx0A cannot freeze the run before the program's response draws.
    """
    if frame_dt <= 0:
        msg = f"frame_dt must be positive, got {frame_dt}"
        raise ValueError(msg)
    events = sorted(key_script, key=lambda event: event[0])
    for time_s, _key, action in events:
        if action not in ("press", "release"):
            msg = f"key event action must be 'press' or 'release', got {action!r}"
            raise ValueError(msg)
        if time_s < 0:
            msg = f"key event time must be non-negative, got {time_s}"
            raise ValueError(msg)
    # Each event is scheduled for the first frame boundary at or after its
    # time: the smallest k with k * frame_dt >= time_s.
    event_frames = [
        math.ceil(time_s / frame_dt - _EVENT_FRAME_EPSILON) for time_s, _key, _a in events
    ]

    machine.resume()
    next_event = 0
    last_hash = display_hash(machine)
    unchanged = 0
    frames = 0
    while frames < max_frames:
        # Apply events whose frame index has been reached: an event scheduled
        # for frame k takes effect once k frames have been advanced.
        while next_event < len(events) and event_frames[next_event] <= frames:
            time_s, key, action = events[next_event]
            if action == "press":
                machine.press_key(key)
            else:
                machine.release_key(key)
            next_event += 1
            unchanged = 0  # scripted input restarts the stability count
        machine.advance(frame_dt)
        frames += 1
        if machine.state is ExecutionState.PAUSED:
            break  # a debug halt stopped the machine
        current = display_hash(machine)
        if current == last_hash:
            unchanged += 1
            if unchanged >= stable_frames and next_event >= len(events):
                break
        else:
            last_hash = current
            unchanged = 0
    return frames
