"""Table-driven CHIP-8 disassembler (debugger-education D2).

Two pure functions backed solely by `opcode_table.py` — the single source of
truth (architecture §8), so disassembly rows and Level-2 explanations cannot
drift:

- `decode_opcode(opcode, address)` decodes one 16-bit big-endian word into a
  frozen `DecodedInstruction` carrying the raw opcode, mnemonic, formatted
  operands, listing text, plain-English summary, registers read/written, flag
  note, and machine effects.
- `disassemble_window(memory, center_address, ...)` decodes a bounded window
  of 2-byte instructions around `center_address` (PC or any address),
  preserving the address's even/odd alignment and clamping cleanly to
  `0x000`-`0xFFE` so a 2-byte fetch never reads past `0xFFF`.

Standard library only; it never imports Qt (spec `core-isolation`).
"""

from collections.abc import Sequence
from dataclasses import dataclass

from .opcode_table import lookup_opcode

MAX_RAM_ADDRESS = 0xFFF
"""Highest RAM address (0xFFF); the last decodable instruction starts at 0xFFE."""

RAM_SIZE = 0x1000
"""Full RAM size in bytes (0x000-0xFFF); windows require a complete image."""

DEFAULT_WINDOW_BEFORE = 8
"""Default instructions decoded before the center address (D2)."""

DEFAULT_WINDOW_AFTER = 16
"""Default instructions decoded after the center address (D2)."""


@dataclass(frozen=True, slots=True)
class DecodedInstruction:
    """One decoded instruction: everything the disassembly and explanation
    panes need, derived from a single `OpcodeSpec` (D1/D2)."""

    address: int
    """The address the instruction starts at (0x000-0xFFE)."""

    opcode: int
    """The raw 16-bit word as fetched (big-endian)."""

    mnemonic: str
    """The family mnemonic, e.g. `ADD` or `UNKNOWN`."""

    operands: str
    """Formatted operands, e.g. `V1, V2` or `0x310`."""

    text: str
    """The disassembly listing line, e.g. `ADD V1, V2` or `UNKNOWN 0x801F`."""

    summary: str
    """The plain-English explanation for the Level-2 pane."""

    registers_read: tuple[str, ...]
    """Register names the instruction reads (range templates expanded)."""

    registers_written: tuple[str, ...]
    """Register names the instruction writes."""

    flag_note: str
    """How VF is affected (or explicitly left untouched)."""

    effects: tuple[str, ...]
    """Machine subsystems touched (memory/stack/display/timer/keypad)."""

    is_defined: bool
    """False for the undefined/no-op fallback entry."""


def decode_opcode(opcode: int, address: int = 0) -> DecodedInstruction:
    """Decode one 16-bit opcode word into its structured representation.

    `address` is recorded for display/navigation (default 0). The raw opcode
    is preserved even for undefined values, which decode to the `UNKNOWN`
    no-op entry without raising (spec `opcode-disassembly`). Opcodes outside
    0x0000-0xFFFF, and addresses outside 0x000-0xFFE (the last decodable
    instruction start), raise `ValueError`.
    """
    if isinstance(opcode, bool) or not isinstance(opcode, int):
        msg = f"opcode must be an integer, got {opcode!r}"
        raise ValueError(msg)
    if not 0 <= opcode <= 0xFFFF:
        msg = f"opcode 0x{opcode:X} is out of range (0x0000-0xFFFF)"
        raise ValueError(msg)
    if isinstance(address, bool) or not isinstance(address, int):
        msg = f"address must be an integer, got {address!r}"
        raise ValueError(msg)
    if not 0 <= address <= 0xFFE:
        msg = f"address 0x{address:X} is out of range (0x000-0xFFE)"
        raise ValueError(msg)
    spec = lookup_opcode(opcode)
    operands = spec.operands(opcode)
    text = f"{spec.mnemonic} {operands}".strip()
    return DecodedInstruction(
        address=address,
        opcode=opcode,
        mnemonic=spec.mnemonic,
        operands=operands,
        text=text,
        summary=spec.describe(opcode),
        registers_read=spec.resolved_registers_read(opcode),
        registers_written=spec.resolved_registers_written(opcode),
        flag_note=spec.flag_note,
        effects=spec.effects,
        is_defined=spec.is_defined,
    )


def disassemble_window(
    memory: bytes | Sequence[int],
    center_address: int,
    *,
    before: int = DEFAULT_WINDOW_BEFORE,
    after: int = DEFAULT_WINDOW_AFTER,
) -> tuple[DecodedInstruction, ...]:
    """Decode a bounded window of instructions around `center_address` (D2).

    `memory` is any byte-like or integer sequence covering 0x000-0xFFF;
    instructions are read 2 bytes big-endian. The window starts `before`
    instructions below the center and ends `after` instructions above,
    preserving `center_address % 2` alignment (an odd PC yields odd-aligned
    rows) and clamping cleanly so every returned address stays within
    0x000-0xFFE — a 2-byte fetch never reads past 0xFFF. A center of 0xFFF
    (reachable as a PC, but not a decodable instruction start) clamps to
    0xFFE, the last decodable start, so the window is never empty and always
    includes that instruction. Addresses outside 0x000-0xFFF, negative
    window sizes, and a `memory` shorter than 4096 bytes raise `ValueError`.
    """
    if isinstance(center_address, bool) or not isinstance(center_address, int):
        msg = f"center address must be an integer, got {center_address!r}"
        raise ValueError(msg)
    if not 0 <= center_address <= MAX_RAM_ADDRESS:
        msg = f"center address 0x{center_address:X} is out of range (0x000-0xFFF)"
        raise ValueError(msg)
    if before < 0 or after < 0:
        msg = f"window sizes must not be negative, got before={before}, after={after}"
        raise ValueError(msg)
    if (
        isinstance(before, bool)
        or not isinstance(before, int)
        or isinstance(after, bool)
        or not isinstance(after, int)
    ):
        msg = f"window sizes must be integers, got before={before!r}, after={after!r}"
        raise ValueError(msg)
    if len(memory) < RAM_SIZE:
        msg = f"memory must cover 0x000-0xFFF (4096 bytes), got {len(memory)} bytes"
        raise ValueError(msg)
    if center_address > 0xFFE:
        center_address = 0xFFE  # 0xFFF is a PC, not an instruction start
    parity = center_address & 1
    low = max(0, center_address - 2 * before)
    if (low & 1) != parity:
        low += 1  # keep the 2-byte step aligned with the center address
    high = min(0xFFE, center_address + 2 * after)
    entries: list[DecodedInstruction] = []
    address = low
    while address <= high:
        word = (memory[address] << 8) | memory[(address + 1) & 0xFFF]
        entries.append(decode_opcode(word, address))
        address += 2
    return tuple(entries)
