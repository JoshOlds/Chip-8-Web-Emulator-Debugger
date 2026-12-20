"""ROM loading and validation for the emulation core.

A ROM is valid iff it is non-empty and fits the loadable region 0x200-0xFFF
(3584 bytes); anything else raises the typed `RomError` so callers (later,
the GUI) can present a graceful error instead of crashing (requirements
§5.2, §6; architecture §5). Programs load at 0x200; 0x000-0x1FF stays
reserved for the interpreter. Standard library only (spec `core-isolation`).
"""

ROM_LOAD_ADDRESS = 0x200
"""Address where ROM bytes are placed (interpreter area is 0x000-0x1FF)."""

ROM_MAX_SIZE = 0x1000 - ROM_LOAD_ADDRESS
"""Maximum ROM size in bytes: the loadable region 0x200-0xFFF (3584 bytes)."""


class RomError(Exception):
    """Raised when a ROM cannot be loaded: empty or oversized."""


def validate_rom(data: bytes) -> None:
    """Raise `RomError` unless `data` is a loadable ROM.

    Valid iff non-empty and at most `ROM_MAX_SIZE` bytes. Callers validate
    before mutating any machine state, so a rejection leaves the machine
    unchanged (design decision 7).
    """
    if not data:
        msg = "ROM is empty"
        raise RomError(msg)
    if len(data) > ROM_MAX_SIZE:
        msg = f"ROM is {len(data)} bytes; maximum is {ROM_MAX_SIZE} bytes (loads at 0x200-0xFFF)"
        raise RomError(msg)
