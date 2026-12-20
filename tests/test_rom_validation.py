"""Boundary tests for ROM validation (task 2.1).

Spec `core-emulation`: "ROM loading and validation" — non-empty and at most
3584 bytes (loadable region 0x200-0xFFF); otherwise a typed ROM error.
"""

import pytest

from chip8.core.rom import ROM_LOAD_ADDRESS, ROM_MAX_SIZE, RomError, validate_rom


def test_loadable_region_constants() -> None:
    """ROMs load at 0x200; the loadable region holds exactly 3584 bytes."""
    assert ROM_LOAD_ADDRESS == 0x200
    assert ROM_MAX_SIZE == 3584


def test_one_byte_rom_is_valid() -> None:
    """The smallest possible ROM (1 byte) is valid."""
    validate_rom(b"\x00")


def test_exactly_maximum_rom_is_valid() -> None:
    """A ROM of exactly 3584 bytes fills the loadable region and is valid."""
    validate_rom(bytes(ROM_MAX_SIZE))


def test_empty_rom_is_rejected() -> None:
    """An empty ROM raises RomError."""
    with pytest.raises(RomError):
        validate_rom(b"")


def test_oversized_rom_is_rejected() -> None:
    """One byte past the loadable region raises RomError."""
    with pytest.raises(RomError):
        validate_rom(bytes(ROM_MAX_SIZE + 1))
