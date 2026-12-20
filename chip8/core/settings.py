"""Application settings schema: Qt-free model, defaults, and validation.

The single settings schema for Phase 3 (design decision D8; architecture
§10): speed, display scaling mode, GUI tick rate, the sprite Y-wrap quirk,
and the optional window geometry / dock layout payloads. The model is a frozen value object with
strict coercion — safe equivalents (e.g. an int speed) are normalized to
the canonical types, and anything that cannot be validated safely raises
the typed `SettingsError`. Per-field validators are public so the GUI
persistence layer (Phase 3, `chip8/gui/persistence.py`) can recover one
field at a time from corrupt stored data.

Speed bounds are owned by `Machine.set_speed` (spec `execution-timing`);
this module imports them so there is a single source of truth. Standard
library only; it never imports Qt (spec `core-isolation`).
"""

import math
from dataclasses import dataclass
from enum import Enum

from .machine import MAX_SPEED, MIN_SPEED

DEFAULT_SPEED = 1.0
"""Default emulation speed multiplier; matches `Machine`'s initial speed."""

MIN_TICK_RATE_HZ = 30
"""Lowest supported GUI tick rate in hertz (design decision D8)."""

MAX_TICK_RATE_HZ = 240
"""Highest supported GUI tick rate in hertz (design decision D8)."""

DEFAULT_TICK_RATE_HZ = 60
"""Default GUI tick rate: the product owner's decision (architecture §16)."""

DEFAULT_SPRITE_WRAP_Y = False
"""Sprite Y-wrap quirk defaults to clip so the curated bundled library
(including Blitz) plays correctly out of the box (main-window D13)."""


class SettingsError(ValueError):
    """Raised when a settings value fails schema validation.

    Subclasses `ValueError` so callers that already treat bad numeric input
    as a `ValueError` (e.g. `Machine.set_speed`) keep working unchanged.
    """


class ScalingMode(Enum):
    """Display scaling mode (architecture §5.3, §10).

    INTEGER renders crisp whole-number pixel scaling (the default); SMOOTH
    stretches the display to fit with Qt's smooth transformation.
    """

    INTEGER = "integer"
    SMOOTH = "smooth"


def validate_speed(value: object) -> float:
    """Validate and coerce an emulation speed multiplier.

    Accepts finite ints or floats within `[MIN_SPEED, MAX_SPEED]`; bools
    and any other type are rejected. Returns the value as a float.
    """
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        msg = f"speed must be a number, got {value!r}"
        raise SettingsError(msg)
    speed = float(value)
    if not math.isfinite(speed):
        msg = f"speed must be finite, got {value!r}"
        raise SettingsError(msg)
    if not MIN_SPEED <= speed <= MAX_SPEED:
        msg = f"speed {speed} is out of range [{MIN_SPEED}, {MAX_SPEED}]"
        raise SettingsError(msg)
    return speed


def validate_scaling(value: object) -> ScalingMode:
    """Validate and coerce a display scaling mode.

    Accepts a `ScalingMode` or its exact string value (`"integer"` or
    `"smooth"`); anything else is rejected.
    """
    if isinstance(value, ScalingMode):
        return value
    if isinstance(value, str):
        try:
            return ScalingMode(value)
        except ValueError:
            pass
    msg = f"scaling mode must be 'integer' or 'smooth', got {value!r}"
    raise SettingsError(msg)


def validate_tick_rate(value: object) -> int:
    """Validate and coerce a GUI tick rate in hertz.

    Accepts ints within `[MIN_TICK_RATE_HZ, MAX_TICK_RATE_HZ]`; bools,
    floats, and any other type are rejected.
    """
    if isinstance(value, bool) or not isinstance(value, int):
        msg = f"tick rate must be an integer, got {value!r}"
        raise SettingsError(msg)
    if not MIN_TICK_RATE_HZ <= value <= MAX_TICK_RATE_HZ:
        msg = f"tick rate {value} is out of range [{MIN_TICK_RATE_HZ}, {MAX_TICK_RATE_HZ}]"
        raise SettingsError(msg)
    return value


def validate_sprite_wrap(value: object) -> bool:
    """Validate and coerce the sprite Y-wrap quirk.

    Accepts a bool and nothing else — ints, strings, and `None` are rejected,
    so a corrupt stored value recovers to the validated default instead of
    being silently coerced (D9; spec `settings-persistence`).
    """
    if not isinstance(value, bool):
        msg = f"sprite Y-wrap quirk must be a bool, got {value!r}"
        raise SettingsError(msg)
    return value


def validate_payload(value: object) -> bytes | None:
    """Validate and coerce an optional geometry/layout byte payload.

    Accepts `None` (not stored yet) or bytes-like values (`bytes`,
    `bytearray`, `memoryview`), coerced to immutable `bytes`. Anything
    else is rejected — payloads are opaque serialized Qt state, never text.
    """
    if value is None:
        return None
    if isinstance(value, (bytes, bytearray, memoryview)):
        return bytes(value)
    msg = f"payload must be bytes or None, got {type(value).__name__}"
    raise SettingsError(msg)


@dataclass(frozen=True, slots=True)
class AppSettings:
    """The validated application settings schema (design decision D8).

    Immutable: every field is validated (and safely coerced) at construction,
    so an invalid value can never mutate or replace a previously valid
    settings instance (spec `settings-persistence`: "Invalid setting is
    rejected"). The geometry and dock layout payloads are optional: `None`
    means nothing has been persisted yet.
    """

    speed: float = DEFAULT_SPEED
    scaling: ScalingMode = ScalingMode.INTEGER
    tick_rate_hz: int = DEFAULT_TICK_RATE_HZ
    sprite_wrap_y: bool = DEFAULT_SPRITE_WRAP_Y
    window_geometry: bytes | None = None
    dock_layout: bytes | None = None

    def __post_init__(self) -> None:
        # Strict coercion through the public validators: normalization is
        # allowed only where it is safe (int->float, bytearray->bytes,
        # exact string->enum); everything else raises SettingsError.
        object.__setattr__(self, "speed", validate_speed(self.speed))
        object.__setattr__(self, "scaling", validate_scaling(self.scaling))
        object.__setattr__(self, "tick_rate_hz", validate_tick_rate(self.tick_rate_hz))
        object.__setattr__(self, "sprite_wrap_y", validate_sprite_wrap(self.sprite_wrap_y))
        object.__setattr__(self, "window_geometry", validate_payload(self.window_geometry))
        object.__setattr__(self, "dock_layout", validate_payload(self.dock_layout))
