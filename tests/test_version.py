"""Version single-source guard: package.json is the canonical version.

The web UI reads `package.json` at runtime to display the version, so
`pyproject.toml` and the CHANGELOG entry must match it. This test fails
loudly if a version bump updates one file but not the others.
"""

import json
import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SEMVER = re.compile(r"^\d+\.\d+\.\d+$")


def _package_version() -> str:
    return json.loads((ROOT / "package.json").read_text(encoding="utf-8"))["version"]


def test_version_is_semver() -> None:
    assert SEMVER.match(_package_version())


def test_pyproject_version_matches_package_json() -> None:
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert pyproject["project"]["version"] == _package_version()


def test_changelog_has_entry_for_current_version() -> None:
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    assert f"## [{_package_version()}]" in changelog
