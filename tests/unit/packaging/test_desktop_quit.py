"""Quitting the desktop app leaves nothing behind (macOS icon only).

`packaging/Opengrader.command` is what the icon opens in a terminal window.
Terminal.app keeps a finished window open, so after a clean exit the script
asks Terminal to close it; kitty is told to quit with its last window by the
app bundle's stub. Neither applies to the `opengrader` terminal command.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
PACKAGING = REPO_ROOT / "packaging"

pytestmark = pytest.mark.skipif(
    sys.platform == "win32", reason="the .command entry point is macOS-only"
)


def test_only_a_window_holding_just_this_session_is_closed():
    script = (PACKAGING / "Opengrader.command").read_text(encoding="utf-8")

    assert "(count of tabs of w) is 1 and (tty of tab 1 of w) is target" in script


def test_installer_ships_the_entry_point_and_kitty_quits_with_its_window():
    installer = (PACKAGING / "install.sh").read_text(encoding="utf-8")

    assert '"$SRC/packaging/Opengrader.command" "$ROOT/Opengrader.command"' in installer
    assert "--args -o macos_quit_when_last_window_closed=yes" in installer


def test_the_terminal_command_never_closes_a_window():
    # `opengrader` typed in someone's own terminal must leave that terminal alone.
    for name in ("opengrader", "bootstrap.sh"):
        text = (PACKAGING / name).read_text(encoding="utf-8")
        assert "osascript" not in text, name
        assert "macos_quit_when_last_window_closed" not in text, name
