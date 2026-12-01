"""The installed app leaves out the checkout's developer-only folders.

``install.sh``, ``bootstrap.sh``, ``install.ps1`` and ``bootstrap.ps1`` each
carry their own copy of the list (none of them can import the others), so a
folder added to one and not the rest would be copied on one system only.
"""

from __future__ import annotations

import re
from pathlib import Path

PACKAGING = Path(__file__).resolve().parents[3] / "packaging"

# What the installed app needs to build and run: never on the list.
_RUNTIME = {"src", "packaging", "pyproject.toml", "uv.lock", "README.md", "LICENSE", "THIRD_PARTY_LICENSES"}


def _sh_list(name: str) -> list[str]:
    match = re.search(r"^\s*DEV_ONLY=\(([^)]*)\)", (PACKAGING / name).read_text(), re.M)
    assert match, f"{name} has no DEV_ONLY=(...) list"
    return match.group(1).split()


def _ps1_list(name: str) -> list[str]:
    match = re.search(r"^\s*\$devOnly = @\(([^)]*)\)", (PACKAGING / name).read_text(), re.M)
    assert match, f"{name} has no $devOnly = @(...) list"
    return re.findall(r"'([^']+)'", match.group(1))


def test_all_four_scripts_leave_out_the_same_folders() -> None:
    lists = {
        "install.sh": _sh_list("install.sh"),
        "bootstrap.sh": _sh_list("bootstrap.sh"),
        "install.ps1": _ps1_list("install.ps1"),
        "bootstrap.ps1": _ps1_list("bootstrap.ps1"),
    }
    expected = lists["install.sh"]
    assert "samples" in expected and "tests" in expected
    for name, folders in lists.items():
        assert folders == expected, f"{name} differs from install.sh"


def test_nothing_the_app_needs_is_left_out() -> None:
    assert not _RUNTIME & set(_sh_list("install.sh"))


def test_the_bootstrap_cleans_only_the_per_user_copy() -> None:
    # APP_DIR is the checkout itself when the launcher runs from one; the
    # cleanup must never reach it.
    sh = (PACKAGING / "bootstrap.sh").read_text()
    assert 'if [[ "$APP_DIR" == "$SCRIPT_DIR/app" ]]; then' in sh
    ps1 = (PACKAGING / "bootstrap.ps1").read_text()
    assert "if ($AppDir -eq (Join-Path $PSScriptRoot 'app')) {" in ps1
