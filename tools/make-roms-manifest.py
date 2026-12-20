#!/usr/bin/env python3
"""Generate roms/roms.json — the bundled ROM manifest for the web app.

Static hosts have no directory listing, so the ROM list UI reads this
manifest instead of scanning the folder. Run from the repo root:

    python tools/make-roms-manifest.py

Entries are deterministic: one per supported ROM file, sorted by filename,
with size and SHA-256 integrity values (rom-library spec: provenance record).
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
ROMS_DIR = REPO_ROOT / "roms"
MANIFEST_PATH = ROMS_DIR / "roms.json"

SUPPORTED_EXTENSIONS = {".ch8", ".c8", ".rom", ".bin"}


def build_manifest(roms_dir: Path) -> dict[str, object]:
    """Build the manifest dict for every supported ROM file in `roms_dir`."""
    entries: list[dict[str, object]] = []
    for path in sorted(roms_dir.iterdir(), key=lambda item: item.name):
        if not path.is_file() or path.suffix.lower() not in SUPPORTED_EXTENSIONS:
            continue
        raw = path.read_bytes()
        entries.append(
            {
                "name": path.stem,
                "file": path.name,
                "size": len(raw),
                "sha256": hashlib.sha256(raw).hexdigest(),
            }
        )
    return {"roms": entries}


def main() -> None:
    manifest = build_manifest(ROMS_DIR)
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {MANIFEST_PATH} with {len(manifest['roms'])} ROM entries")


if __name__ == "__main__":
    main()
