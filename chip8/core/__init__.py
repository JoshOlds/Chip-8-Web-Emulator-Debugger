"""Emulation core — standard library only.

This package must never import a GUI toolkit (the web UI lives in `js/` and
talks to the core through Pyodide). The boundary is enforced by the test
suite in `tests/`.
"""
