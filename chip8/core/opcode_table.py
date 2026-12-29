"""Single source of truth for CHIP-8 opcode metadata (debugger-education D1).

Every standard Cowgod §3.1 instruction is defined once here as a declarative
`OpcodeSpec`: mask/pattern for matching, mnemonic, operand template, plain-English
description template, flag note, and the registers read/written plus the machine
subsystems each instruction touches. The disassembler (`chip8/core/disasm.py`)
and the Level-2 opcode explanation pane both derive from this one table, so
disassembly text and educational metadata cannot drift (architecture §8).

Masking order is most-specific first: exact 16-bit matches (`00E0`, `00EE`),
then `Ex9E`/`ExA1`, then the `Fx` sub-opcodes, the `5xy0`/`8xy_` nibble-level
patterns, then the whole-nibble families (`0nnn` ... `Dxyn`). Anything that
matches no entry falls through to the `UNKNOWN` no-op fallback, mirroring the
core's treatment of undefined opcode combinations (`Machine._execute`).

Standard library only; it never imports Qt (spec `core-isolation`).
"""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class OpcodeSpec:
    """One opcode family entry: how to match it and what to say about it.

    `mask`/`pattern` identify the family: an opcode matches when
    ``(opcode & mask) == pattern``. The remaining fields are templates —
    ``{Vx}``, ``{Vy}``, ``{n}``, ``{kk}``, ``{nnn}``, and ``{raw}`` are
    substituted from the decoded 16-bit word (see `_fields`). A register token
    of the form ``V0..{Vx}`` expands to the full V0..Vx list at decode time.
    """

    mask: int
    pattern: int
    mnemonic: str
    operand_template: str
    """Operand string template, e.g. ``"{Vx}, {kk}"``."""

    description_template: str
    """Plain-English explanation template for the Level-2 pane."""

    flag_note: str
    """How VF is affected (or explicitly left untouched) by this instruction."""

    registers_read: tuple[str, ...]
    """Register names read, with `{Vx}`/`{Vy}`/`V0..{Vx}` templates."""

    registers_written: tuple[str, ...]
    """Register names written, with the same template syntax."""

    effects: tuple[str, ...]
    """Machine subsystems touched: memory-read, memory-write, display-clear,
    display-write, stack-read, stack-write, timer-read, timer-write,
    keypad-read. An empty tuple means the instruction touches no subsystem
    beyond the registers."""

    is_defined: bool = True
    """False only for the UNKNOWN fallback entry."""

    def matches(self, opcode: int) -> bool:
        """True when `opcode` belongs to this family."""
        return (opcode & self.mask) == self.pattern

    def operands(self, opcode: int) -> str:
        """The formatted operand string for `opcode`."""
        return self.operand_template.format(**_fields(opcode))

    def describe(self, opcode: int) -> str:
        """The plain-English explanation for `opcode`."""
        return self.description_template.format(**_fields(opcode))

    def resolved_registers_read(self, opcode: int) -> tuple[str, ...]:
        """Registers read by `opcode`, with range templates expanded."""
        return _resolve_registers(self.registers_read, opcode)

    def resolved_registers_written(self, opcode: int) -> tuple[str, ...]:
        """Registers written by `opcode`, with range templates expanded."""
        return _resolve_registers(self.registers_written, opcode)


def _fields(opcode: int) -> dict[str, object]:
    """The substitution values for opcode templates.

    `x`/`y` are the nibble register indices, `n` the low nibble, `kk` the low
    byte, `nnn` the 12-bit address, and `raw` the full 16-bit word. Register
    tokens render as `V0`-`VF`; `kk`/`nnn` render as hex (`0x3F`, `0x310`).
    """
    x = (opcode >> 8) & 0xF
    y = (opcode >> 4) & 0xF
    return {
        "Vx": f"V{x:X}",
        "Vy": f"V{y:X}",
        "n": opcode & 0xF,
        "kk": f"0x{opcode & 0xFF:02X}",
        "nnn": f"0x{opcode & 0xFFF:03X}",
        "raw": f"0x{opcode & 0xFFFF:04X}",
    }


def _resolve_registers(templates: tuple[str, ...], opcode: int) -> tuple[str, ...]:
    """Expand `V0..{Vx}` range templates into explicit register names."""
    limit = (opcode >> 8) & 0xF  # the {Vx} nibble bounds a range template
    resolved: list[str] = []
    for token in templates:
        if token == "V0..{Vx}":
            resolved.extend(f"V{i:X}" for i in range(limit + 1))
        else:
            resolved.append(token.format(**_fields(opcode)))
    return tuple(resolved)


_UNTOUCHED_FLAG = "VF is unchanged."

# Ordered most-specific mask to least-specific (debugger-education D1).
_OPCODES: tuple[OpcodeSpec, ...] = (
    # -- 0-family exact matches (before the 0nnn catch-all) ------------------
    OpcodeSpec(
        0xFFFF,
        0x00E0,
        "CLS",
        "",
        "Clears the entire 64x32 display to blank.",
        _UNTOUCHED_FLAG,
        (),
        (),
        ("display-clear",),
    ),
    OpcodeSpec(
        0xFFFF,
        0x00EE,
        "RET",
        "",
        "Returns from a subroutine: pops the top stack level into the PC.",
        _UNTOUCHED_FLAG,
        (),
        (),
        ("stack-read",),
    ),
    # -- E-family key-skip opcodes (before the F/E nibble families) ----------
    OpcodeSpec(
        0xF0FF,
        0xE09E,
        "SKP",
        "{Vx}",
        "Skips the next instruction when the keypad key named by {Vx} is currently pressed down.",
        _UNTOUCHED_FLAG,
        ("{Vx}",),
        (),
        ("keypad-read",),
    ),
    OpcodeSpec(
        0xF0FF,
        0xE0A1,
        "SKNP",
        "{Vx}",
        "Skips the next instruction when the keypad key named by {Vx} is not currently pressed.",
        _UNTOUCHED_FLAG,
        ("{Vx}",),
        (),
        ("keypad-read",),
    ),
    # -- F-family sub-opcodes (exact low byte within the F nibble) ----------
    OpcodeSpec(
        0xF0FF,
        0xF007,
        "LD",
        "{Vx}, DT",
        "Copies the delay timer into {Vx}. The delay timer decrements on its own 60 Hz schedule.",
        _UNTOUCHED_FLAG,
        (),
        ("{Vx}",),
        ("timer-read",),
    ),
    OpcodeSpec(
        0xF0FF,
        0xF00A,
        "LD",
        "{Vx}, K",
        "Blocks execution until a keypad key is pressed and released, then "
        "stores that key's value in {Vx}. Timers keep running while blocked.",
        _UNTOUCHED_FLAG,
        (),
        ("{Vx}",),
        ("keypad-read",),
    ),
    OpcodeSpec(
        0xF0FF,
        0xF015,
        "LD",
        "DT, {Vx}",
        "Copies {Vx} into the delay timer.",
        _UNTOUCHED_FLAG,
        ("{Vx}",),
        (),
        ("timer-write",),
    ),
    OpcodeSpec(
        0xF0FF,
        0xF018,
        "LD",
        "ST, {Vx}",
        "Copies {Vx} into the sound timer.",
        _UNTOUCHED_FLAG,
        ("{Vx}",),
        (),
        ("timer-write",),
    ),
    OpcodeSpec(
        0xF0FF,
        0xF01E,
        "ADD",
        "I, {Vx}",
        "Adds {Vx} to the index register I as a plain 16-bit sum (no masking to 12 bits).",
        _UNTOUCHED_FLAG,
        ("I", "{Vx}"),
        ("I",),
        (),
    ),
    OpcodeSpec(
        0xF0FF,
        0xF029,
        "LD",
        "F, {Vx}",
        "Sets I to the memory address of the 8x5 font glyph for the digit {Vx} & 0xF.",
        _UNTOUCHED_FLAG,
        ("{Vx}",),
        ("I",),
        (),
    ),
    OpcodeSpec(
        0xF0FF,
        0xF033,
        "LD",
        "B, {Vx}",
        "Stores the decimal (BCD) digits of {Vx} at memory I, I+1, and I+2: "
        "hundreds, tens, then ones.",
        _UNTOUCHED_FLAG,
        ("{Vx}",),
        (),
        ("memory-write",),
    ),
    OpcodeSpec(
        0xF0FF,
        0xF055,
        "LD",
        "[I], V0..{Vx}",
        "Stores registers V0 through {Vx} into consecutive memory bytes "
        "starting at I. I itself is not modified.",
        _UNTOUCHED_FLAG,
        ("V0..{Vx}",),
        (),
        ("memory-write",),
    ),
    OpcodeSpec(
        0xF0FF,
        0xF065,
        "LD",
        "{Vx}, [I]",
        "Loads registers V0 through {Vx} from consecutive memory bytes "
        "starting at I. I itself is not modified.",
        _UNTOUCHED_FLAG,
        (),
        ("V0..{Vx}",),
        ("memory-read",),
    ),
    # -- 5xy0 and 8xy_ nibble-level patterns --------------------------------
    OpcodeSpec(
        0xF00F,
        0x5000,
        "SE",
        "{Vx}, {Vy}",
        "Skips the next instruction when {Vx} equals {Vy}.",
        _UNTOUCHED_FLAG,
        ("{Vx}", "{Vy}"),
        (),
        (),
    ),
    OpcodeSpec(
        0xF00F,
        0x8000,
        "SET",
        "{Vx}, {Vy}",
        "Sets {Vx} to the value of {Vy}.",
        _UNTOUCHED_FLAG,
        ("{Vy}",),
        ("{Vx}",),
        (),
    ),
    OpcodeSpec(
        0xF00F,
        0x8001,
        "OR",
        "{Vx}, {Vy}",
        "Bitwise OR: {Vx} becomes {Vx} OR {Vy}.",
        _UNTOUCHED_FLAG,
        ("{Vx}", "{Vy}"),
        ("{Vx}",),
        (),
    ),
    OpcodeSpec(
        0xF00F,
        0x8002,
        "AND",
        "{Vx}, {Vy}",
        "Bitwise AND: {Vx} becomes {Vx} AND {Vy}.",
        _UNTOUCHED_FLAG,
        ("{Vx}", "{Vy}"),
        ("{Vx}",),
        (),
    ),
    OpcodeSpec(
        0xF00F,
        0x8003,
        "XOR",
        "{Vx}, {Vy}",
        "Bitwise XOR: {Vx} becomes {Vx} XOR {Vy}.",
        _UNTOUCHED_FLAG,
        ("{Vx}", "{Vy}"),
        ("{Vx}",),
        (),
    ),
    OpcodeSpec(
        0xF00F,
        0x8004,
        "ADD",
        "{Vx}, {Vy}",
        "Adds {Vx} and {Vy}; the low 8 bits of the sum are stored in {Vx}.",
        "VF is set to 1 when the sum exceeded 0xFF (carry), otherwise to 0.",
        ("{Vx}", "{Vy}"),
        ("{Vx}", "VF"),
        (),
    ),
    OpcodeSpec(
        0xF00F,
        0x8005,
        "SUB",
        "{Vx}, {Vy}",
        "Subtracts {Vy} from {Vx}; the result wraps modulo 256.",
        "VF is set to 1 when {Vx} >= {Vy} (no borrow), otherwise to 0.",
        ("{Vx}", "{Vy}"),
        ("{Vx}", "VF"),
        (),
    ),
    OpcodeSpec(
        0xF00F,
        0x8006,
        "SHR",
        "{Vx}",
        "Shifts {Vx} right by one bit.",
        "VF receives the bit shifted out of {Vx} (its old least-significant bit).",
        ("{Vx}",),
        ("{Vx}", "VF"),
        (),
    ),
    OpcodeSpec(
        0xF00F,
        0x8007,
        "SUBN",
        "{Vx}, {Vy}",
        "Subtracts {Vx} from {Vy} (the reverse direction); the result wraps modulo 256.",
        "VF is set to 1 when {Vy} >= {Vx} (no borrow), otherwise to 0.",
        ("{Vy}", "{Vx}"),
        ("{Vx}", "VF"),
        (),
    ),
    OpcodeSpec(
        0xF00F,
        0x800E,
        "SHL",
        "{Vx}",
        "Shifts {Vx} left by one bit, discarding the top bit.",
        "VF receives the bit shifted out of {Vx} (its old most-significant bit).",
        ("{Vx}",),
        ("{Vx}", "VF"),
        (),
    ),
    # -- Whole-nibble families (least specific; 0nnn last of these) ----------
    OpcodeSpec(
        0xF000,
        0x1000,
        "JP",
        "{nnn}",
        "Jumps unconditionally to address {nnn}.",
        _UNTOUCHED_FLAG,
        (),
        (),
        (),
    ),
    OpcodeSpec(
        0xF000,
        0x2000,
        "CALL",
        "{nnn}",
        "Calls the subroutine at {nnn}: pushes the return address onto the "
        "stack, then jumps there.",
        _UNTOUCHED_FLAG,
        (),
        (),
        ("stack-write",),
    ),
    OpcodeSpec(
        0xF000,
        0x3000,
        "SE",
        "{Vx}, {kk}",
        "Skips the next instruction when {Vx} equals {kk}.",
        _UNTOUCHED_FLAG,
        ("{Vx}",),
        (),
        (),
    ),
    OpcodeSpec(
        0xF000,
        0x4000,
        "SNE",
        "{Vx}, {kk}",
        "Skips the next instruction when {Vx} does not equal {kk}.",
        _UNTOUCHED_FLAG,
        ("{Vx}",),
        (),
        (),
    ),
    OpcodeSpec(
        0xF000,
        0x6000,
        "LD",
        "{Vx}, {kk}",
        "Sets {Vx} to the constant {kk}.",
        _UNTOUCHED_FLAG,
        (),
        ("{Vx}",),
        (),
    ),
    OpcodeSpec(
        0xF000,
        0x7000,
        "ADD",
        "{Vx}, {kk}",
        "Adds the constant {kk} to {Vx}; the result wraps modulo 256.",
        # Deliberately distinct from 8xy4: the carry flag is not involved.
        "VF is unchanged (no carry flag is involved, unlike 8xy4).",
        ("{Vx}",),
        ("{Vx}",),
        (),
    ),
    OpcodeSpec(
        0xF00F,
        0x9000,
        "SNE",
        "{Vx}, {Vy}",
        "Skips the next instruction when {Vx} does not equal {Vy}.",
        _UNTOUCHED_FLAG,
        ("{Vx}", "{Vy}"),
        (),
        (),
    ),
    OpcodeSpec(
        0xF000,
        0xA000,
        "LD",
        "I, {nnn}",
        "Sets the index register I to the address {nnn}.",
        _UNTOUCHED_FLAG,
        (),
        ("I",),
        (),
    ),
    OpcodeSpec(
        0xF000,
        0xB000,
        "JP",
        "V0, {nnn}",
        "Jumps to the address {nnn} plus the value of V0 (the sum is masked to 12 bits).",
        _UNTOUCHED_FLAG,
        ("V0",),
        (),
        (),
    ),
    OpcodeSpec(
        0xF000,
        0xC000,
        "RND",
        "{Vx}, {kk}",
        "Sets {Vx} to a random byte ANDed with {kk} (the machine's seeded generator).",
        _UNTOUCHED_FLAG,
        (),
        ("{Vx}",),
        (),
    ),
    OpcodeSpec(
        0xF000,
        0xD000,
        "DRW",
        "{Vx}, {Vy}, {n}",
        "Draws an {n}-byte sprite from memory at I, XORed onto the display "
        "at position (Vx, Vy). Sprite pixels wrap at the right edge; bottom-"
        "edge behavior depends on the sprite Y-wrap quirk. Overlapping pixels "
        "are erased, and VF reports whether the draw caused a collision "
        "(erased at least one pixel).",
        "VF is set to 1 when the draw erased at least one pixel (a collision), otherwise to 0.",
        ("{Vx}", "{Vy}", "I"),
        ("VF",),
        ("memory-read", "display-write"),
    ),
    # 0nnn (SYS) last: modern interpreters ignore it (Cowgod §3.1).
    OpcodeSpec(
        0xF000,
        0x0000,
        "SYS",
        "{nnn}",
        "Calls the machine-language routine at {nnn}; modern interpreters "
        "ignore this instruction, so the core treats it as a no-op skip.",
        _UNTOUCHED_FLAG,
        (),
        (),
        (),
    ),
)

UNKNOWN = OpcodeSpec(
    0x0000,
    0x0000,
    "UNKNOWN",
    "{raw}",
    "Undefined opcode {raw}: not part of the standard Cowgod §3.1 "
    "instruction set. The core treats it as a no-op and simply advances the "
    "program counter.",
    _UNTOUCHED_FLAG,
    (),
    (),
    (),
    is_defined=False,
)
"""Fallback entry for any 16-bit value outside the standard instruction set."""


def lookup_opcode(opcode: int) -> OpcodeSpec:
    """The most specific `OpcodeSpec` matching `opcode`, or `UNKNOWN`.

    Raises `ValueError` for values outside the 16-bit range. Matching walks
    the table in most-specific-to-least-specific order, so `00E0`/`00EE` win
    over `0nnn` and exact `Ex`/`Fx` sub-opcodes win over their nibble family.
    """
    if isinstance(opcode, bool) or not isinstance(opcode, int):
        msg = f"opcode must be an integer, got {opcode!r}"
        raise ValueError(msg)
    if not 0 <= opcode <= 0xFFFF:
        msg = f"opcode 0x{opcode:X} is out of range (0x0000-0xFFFF)"
        raise ValueError(msg)
    for spec in _OPCODES:
        if spec.matches(opcode):
            return spec
    return UNKNOWN


def all_opcodes() -> tuple[OpcodeSpec, ...]:
    """Every defined opcode family entry, in table order (tests/docs)."""
    return _OPCODES
