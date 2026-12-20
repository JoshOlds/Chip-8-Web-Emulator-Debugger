"""Headless tests for the opcode metadata table (debugger-education task 1.1).

Covers every standard Cowgod §3.1 opcode family, the flag-behavior notes the
spec calls out (8xy4/5/6/7/E and Dxyn versus 7xkk), undefined-opcode fallback,
and the single-source-of-truth metadata scenarios from the
`opcode-disassembly` spec delta.
"""

import pytest

from chip8.core.opcode_table import UNKNOWN, all_opcodes, lookup_opcode

# One sample opcode per defined family, with its expected mnemonic. The 35
# entries match Cowgod §3.1 exactly (design D1).
_FAMILY_SAMPLES: tuple[tuple[int, str], ...] = (
    (0x00E0, "CLS"),
    (0x00EE, "RET"),
    (0x0123, "SYS"),
    (0x1234, "JP"),
    (0x2310, "CALL"),
    (0x3125, "SE"),
    (0x4125, "SNE"),
    (0x5120, "SE"),
    (0x6A3F, "LD"),
    (0x7105, "ADD"),
    (0x8120, "SET"),
    (0x8121, "OR"),
    (0x8122, "AND"),
    (0x8123, "XOR"),
    (0x8124, "ADD"),
    (0x8125, "SUB"),
    (0x8126, "SHR"),
    (0x8127, "SUBN"),
    (0x812E, "SHL"),
    (0x9120, "SNE"),
    (0xA123, "LD"),
    (0xB123, "JP"),
    (0xC13F, "RND"),
    (0xD125, "DRW"),
    (0xE19E, "SKP"),
    (0xE1A1, "SKNP"),
    (0xF107, "LD"),
    (0xF10A, "LD"),
    (0xF115, "LD"),
    (0xF118, "LD"),
    (0xF11E, "ADD"),
    (0xF129, "LD"),
    (0xF133, "LD"),
    (0xF155, "LD"),
    (0xF165, "LD"),
)


def test_table_covers_all_35_standard_opcodes() -> None:
    """The table defines exactly the 35 standard Cowgod §3.1 instructions."""
    assert len(all_opcodes()) == 35


@pytest.mark.parametrize(("opcode", "mnemonic"), _FAMILY_SAMPLES)
def test_every_family_decodes_to_expected_mnemonic(opcode: int, mnemonic: str) -> None:
    """Each sample opcode resolves to its family with the right mnemonic."""
    spec = lookup_opcode(opcode)
    assert spec.is_defined
    assert spec.mnemonic == mnemonic


def test_arithmetic_scenario_8xy4_metadata() -> None:
    """Spec scenario: 0x8124 (ADD V1, V2) reports carry behavior and VF write."""
    spec = lookup_opcode(0x8124)
    assert spec.mnemonic == "ADD"
    assert spec.operands(0x8124) == "V1, V2"
    assert spec.resolved_registers_read(0x8124) == ("V1", "V2")
    assert spec.resolved_registers_written(0x8124) == ("V1", "VF")
    assert "carry" in spec.flag_note


@pytest.mark.parametrize(
    ("opcode", "carry_word"),
    (
        (0x8124, "carry"),
        (0x8125, "borrow"),
        (0x8126, "shifted out"),
        (0x8127, "borrow"),
        (0x812E, "shifted out"),
    ),
)
def test_alu_flag_notes(opcode: int, carry_word: str) -> None:
    """Every flag-writing 8xy_ opcode carries its documented VF semantics."""
    assert carry_word in lookup_opcode(opcode).flag_note


def test_7xkk_reports_vf_untouched() -> None:
    """Spec scenario: 0x7105 reads/writes V1 only and notes VF is unchanged."""
    spec = lookup_opcode(0x7105)
    assert spec.mnemonic == "ADD"
    assert spec.resolved_registers_read(0x7105) == ("V1",)
    assert spec.resolved_registers_written(0x7105) == ("V1",)
    assert "VF" not in spec.resolved_registers_written(0x7105)
    assert "unchanged" in spec.flag_note


def test_immediate_load_scenario_6xkk() -> None:
    """Spec scenario: 0x6A3F decodes as LD VA, 0x3F with an explanatory text."""
    spec = lookup_opcode(0x6A3F)
    assert spec.mnemonic == "LD"
    assert spec.operands(0x6A3F) == "VA, 0x3F"
    description = spec.describe(0x6A3F)
    assert "VA" in description
    assert "0x3F" in description


def test_call_scenario_2nnn_formats_12_bit_target() -> None:
    """Spec scenario: 0x2310 decodes as CALL with target formatted 0x310."""
    spec = lookup_opcode(0x2310)
    assert spec.mnemonic == "CALL"
    assert spec.operands(0x2310) == "0x310"
    assert spec.effects == ("stack-write",)


def test_draw_scenario_0xd125_metadata() -> None:
    """Spec scenario: 0xD125 reports I/memory reads, VF/display writes."""
    spec = lookup_opcode(0xD125)
    assert spec.mnemonic == "DRW"
    assert spec.operands(0xD125) == "V1, V2, 5"
    assert spec.resolved_registers_read(0xD125) == ("V1", "V2", "I")
    assert spec.resolved_registers_written(0xD125) == ("VF",)
    assert "memory-read" in spec.effects
    assert "display-write" in spec.effects
    description = spec.describe(0xD125)
    assert "sprite" in description.lower()
    assert "collision" in description.lower()
    assert "VF" in spec.flag_note


def test_specific_masks_win_over_families() -> None:
    """00E0/00EE match before 0nnn; Ex9E/ExA1 match before any fallback."""
    assert lookup_opcode(0x00E0).mnemonic == "CLS"
    assert lookup_opcode(0x00EE).mnemonic == "RET"
    assert lookup_opcode(0x0123).mnemonic == "SYS"
    assert lookup_opcode(0xE19E).mnemonic == "SKP"
    assert lookup_opcode(0xE1A1).mnemonic == "SKNP"


@pytest.mark.parametrize(
    "opcode",
    (
        0x801F,  # 8xyF: undefined ALU combination (no-op in the core)
        0xF099,  # Fx99: undefined F sub-opcode
        0x5121,  # 5xy1: only 5xy0 is defined
        0xE19F,  # Ex9F: only Ex9E/ExA1 are defined
    ),
)
def test_undefined_opcodes_fall_back_to_unknown(opcode: int) -> None:
    """Undefined combinations decode as the UNKNOWN no-op fallback."""
    spec = lookup_opcode(opcode)
    assert spec is UNKNOWN
    assert not spec.is_defined
    assert spec.operands(opcode) == f"0x{opcode:04X}"
    assert "no-op" in spec.describe(opcode)


def test_0nnn_is_defined_sys_not_unknown() -> None:
    """General 0nnn values are the defined SYS no-op skip, not UNKNOWN."""
    spec = lookup_opcode(0x0ABC)
    assert spec.is_defined
    assert spec.mnemonic == "SYS"


def test_range_registers_expand_for_block_moves() -> None:
    """Fx55/Fx65 V0..Vx templates expand to explicit register names."""
    assert lookup_opcode(0xF155).resolved_registers_read(0xF155) == ("V0", "V1")
    assert lookup_opcode(0xF265).resolved_registers_written(0xF265) == (
        "V0",
        "V1",
        "V2",
    )


def test_timer_and_keypad_effect_tags() -> None:
    """Timer and keypad opcodes report the subsystems they touch."""
    assert lookup_opcode(0xF107).effects == ("timer-read",)
    assert lookup_opcode(0xF115).effects == ("timer-write",)
    assert lookup_opcode(0xF118).effects == ("timer-write",)
    assert lookup_opcode(0xE19E).effects == ("keypad-read",)
    assert lookup_opcode(0xF10A).effects == ("keypad-read",)
    assert lookup_opcode(0x00EE).effects == ("stack-read",)
    assert lookup_opcode(0x00E0).effects == ("display-clear",)


def test_out_of_range_opcode_raises() -> None:
    """Lookup rejects values outside the 16-bit opcode space."""
    with pytest.raises(ValueError):
        lookup_opcode(0x10000)
    with pytest.raises(ValueError):
        lookup_opcode(-1)
