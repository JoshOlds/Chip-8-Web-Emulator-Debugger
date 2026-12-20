"""Tests for tools/make-roms-manifest.py — the bundled ROM manifest.

Static hosts have no directory listing, so the web app's ROM list reads
roms/roms.json; these tests pin the manifest's coverage, ordering,
determinism, integrity values, and filtering.
"""

import hashlib
import json
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
ROMS_DIR = REPO_ROOT / "roms"
MANIFEST_PATH = ROMS_DIR / "roms.json"
SCRIPT_PATH = REPO_ROOT / "tools" / "make-roms-manifest.py"

SUPPORTED_EXTENSIONS = {".ch8", ".c8", ".rom", ".bin"}


def _generate_manifest() -> dict:
    result = subprocess.run(
        [sys.executable, str(SCRIPT_PATH)],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    assert result.returncode == 0
    return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))


def _expected_rom_files() -> list[str]:
    return sorted(
        path.name
        for path in ROMS_DIR.iterdir()
        if path.is_file() and path.suffix.lower() in SUPPORTED_EXTENSIONS
    )


def test_manifest_lists_all_rom_files():
    data = _generate_manifest()
    entries = data["roms"]
    assert len(entries) > 0
    assert sorted(entry["file"] for entry in entries) == _expected_rom_files()
    for entry in entries:
        assert entry["name"] == Path(entry["file"]).stem


def test_manifest_sorted_and_deterministic():
    first = _generate_manifest()
    second = _generate_manifest()
    assert first == second
    files = [entry["file"] for entry in first["roms"]]
    assert files == sorted(files)


def test_manifest_sha256_and_size_match_files():
    data = _generate_manifest()
    for entry in data["roms"]:
        raw = (ROMS_DIR / entry["file"]).read_bytes()
        assert entry["size"] == len(raw)
        assert entry["sha256"] == hashlib.sha256(raw).hexdigest()


def test_manifest_ignores_non_rom_entries():
    data = _generate_manifest()
    files = {entry["file"] for entry in data["roms"]}
    assert "README.md" not in files
    assert all(Path(name).suffix.lower() in SUPPORTED_EXTENSIONS for name in files)
