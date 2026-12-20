"""Emulation core — standard library only.

This package must never import Qt or any GUI toolkit (see
`docs/architecture.md` §5 and the `core-isolation` spec). The boundary is
enforced by the test suite in `tests/`.
"""
