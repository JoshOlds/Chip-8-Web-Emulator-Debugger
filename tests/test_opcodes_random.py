"""Tests for Cxnn seeded randomness (task 3.6).

Spec `core-emulation`: "Deterministic randomness" — Vx = a seeded random
byte AND kk (design decision 8), so no bit outside kk is ever set, identical
seeds reproduce the same sequence instruction-for-instruction, and different
seeds diverge. Tests rewind the PC to re-run the one-instruction ROM.
"""

from chip8.core.machine import Machine


def _machine_with(program: bytes) -> Machine:
    """A machine with `program` loaded at 0x200 and the PC ready to run."""
    machine = Machine()
    machine.load_rom(program)
    return machine


def _draw(machine: Machine, register: int) -> int:
    """Execute one Cxnn and return the drawn register value."""
    machine.step_one()
    value = machine.v_registers[register]
    machine._pc = 0x200  # rewind: re-run the one-instruction ROM
    return value


def test_cxnn_never_sets_bits_outside_kk() -> None:
    """Every draw is a submask of kk: random byte AND kk."""
    machine = _machine_with(bytes([0xC1, 0x37]))
    machine.set_rng_seed(1234)
    for _ in range(200):
        drawn = _draw(machine, 1)
        assert drawn & ~0x37 == 0


def test_cxnn_draws_varied_values_with_full_mask() -> None:
    """With kk = 0xFF the draws are raw random bytes: varied, not stuck."""
    machine = _machine_with(bytes([0xC1, 0xFF]))
    machine.set_rng_seed(7)
    drawn = {_draw(machine, 1) for _ in range(100)}
    assert len(drawn) > 50


def test_cxnn_writes_the_named_register() -> None:
    """Cxnn stores into Vx only; the other registers stay untouched."""
    machine = _machine_with(bytes([0xC5, 0xFF]))
    machine.set_rng_seed(3)
    value = _draw(machine, 5)
    assert value <= 0xFF
    assert machine.v_registers[0:5] == (0, 0, 0, 0, 0)


def test_identical_seeds_reproduce_identical_sequences() -> None:
    """The same seed yields the same Cxnn sequence instruction-for-instruction."""

    def sequence(seed: int) -> list[int]:
        machine = _machine_with(bytes([0xC2, 0xCD]))
        machine.set_rng_seed(seed)
        return [_draw(machine, 2) for _ in range(20)]

    assert sequence(99) == sequence(99)


def test_different_seeds_diverge() -> None:
    """Different seeds produce different sequences."""

    def sequence(seed: int) -> list[int]:
        machine = _machine_with(bytes([0xC2, 0xCD]))
        machine.set_rng_seed(seed)
        return [_draw(machine, 2) for _ in range(20)]

    assert sequence(1) != sequence(2)


def test_reset_restarts_the_seeded_sequence() -> None:
    """Reset clears state and reseeds, so the sequence starts over."""
    machine = _machine_with(bytes([0xC1, 0xFF]))
    machine.set_rng_seed(5)
    first_pass = [_draw(machine, 1) for _ in range(5)]
    machine.reset()
    second_pass = [_draw(machine, 1) for _ in range(5)]
    assert first_pass == second_pass
