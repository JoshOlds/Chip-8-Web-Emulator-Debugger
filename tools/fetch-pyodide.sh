#!/usr/bin/env bash
# Download the Pyodide base distribution into vendor/pyodide/.
# Idempotent. Run from the repo root: bash tools/fetch-pyodide.sh
set -euo pipefail

VERSION="0.28.2"
BASE="https://cdn.jsdelivr.net/pyodide/v${VERSION}/full"
DEST="vendor/pyodide"

mkdir -p "$DEST"
for f in pyodide.js pyodide.mjs pyodide.asm.js pyodide.asm.wasm pyodide-lock.json python_stdlib.zip; do
    echo "fetching $f"
    curl -sSfL --max-time 300 -o "$DEST/$f" "$BASE/$f"
done

ls -la "$DEST"
