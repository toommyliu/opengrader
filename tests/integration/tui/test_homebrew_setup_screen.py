from __future__ import annotations

import asyncio

import pytest
from textual.app import App
from textual.widgets import Button, Static

from opengrader.core.homebrew import (
    HOMEBREW_DESCRIPTION,
    HOMEBREW_INSTALL_COMMAND,
    HomebrewError,
)
from opengrader.tui.ui.screens import homebrew_setup_screen
from opengrader.tui.ui.screens.homebrew_setup_screen import HomebrewSetupScreen


class _Host(App):
    def __init__(self) -> None:
        super().__init__()
        self.results: list[bool | None] = []

    def on_mount(self) -> None:
        self.push_screen(HomebrewSetupScreen(), self.results.append)


async def _settle(pilot, predicate, limit: int = 60) -> None:  # noqa: ANN001
    for _ in range(limit):
        await pilot.pause()
        if predicate():
            return


def _text(screen: HomebrewSetupScreen) -> str:
    parts = [str(widget.render()) for widget in screen.query(Static)]
    return " ".join(" ".join(parts).split())


@pytest.fixture
def no_terminal(monkeypatch: pytest.MonkeyPatch) -> list[bool]:
    opened: list[bool] = []
    monkeypatch.setattr(
        homebrew_setup_screen, "open_installer_in_terminal", lambda: opened.append(True)
    )
    return opened


def test_it_explains_homebrew_before_anything_runs(no_terminal: list[bool]) -> None:
    async def run() -> None:
        app = _Host()
        async with app.run_test(size=(120, 50)) as pilot:
            await pilot.pause()
            screen = app.screen
            assert isinstance(screen, HomebrewSetupScreen)
            text = _text(screen)
            assert HOMEBREW_DESCRIPTION in text
            assert "https://brew.sh" in text
            assert "Opengrader works without it" in text
            assert "Install Tesseract" in text and "Node.js" in text
            assert "brew upgrade" in text
            assert "password" in text and "Run checks" in text
            assert HOMEBREW_INSTALL_COMMAND in text
            # Enter alone starts nothing.
            assert screen.focused is screen.query_one("#homebrew-cancel", Button)
            assert no_terminal == []

    asyncio.run(run())


def test_open_in_terminal_hands_off_and_closes(no_terminal: list[bool]) -> None:
    async def run() -> None:
        app = _Host()
        async with app.run_test(size=(120, 50)) as pilot:
            await pilot.pause()
            await pilot.click("#homebrew-open")
            await _settle(pilot, lambda: bool(app.results))
            assert no_terminal == [True]
            assert app.results == [True]

    asyncio.run(run())


def test_a_terminal_that_will_not_open_keeps_the_dialog_with_the_reason(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail() -> None:
        raise HomebrewError("Terminal could not be opened (exit 1).")

    monkeypatch.setattr(homebrew_setup_screen, "open_installer_in_terminal", fail)

    async def run() -> None:
        app = _Host()
        async with app.run_test(size=(120, 50)) as pilot:
            await pilot.pause()
            await pilot.click("#homebrew-open")
            await pilot.pause()
            screen = app.screen
            assert isinstance(screen, HomebrewSetupScreen)
            status = screen.query_one("#homebrew-status", Static)
            assert status.display is True
            assert "could not be opened" in str(status.render())
            assert "Copy command" in str(status.render())
            assert app.results == []

    asyncio.run(run())


def test_copy_command_copies_the_official_command(
    monkeypatch: pytest.MonkeyPatch, no_terminal: list[bool]
) -> None:
    copied: list[str] = []

    def fake_copy(app, text: str) -> bool:  # noqa: ANN001
        copied.append(text)
        return True

    monkeypatch.setattr(homebrew_setup_screen, "copy_text", fake_copy)

    async def run() -> None:
        app = _Host()
        async with app.run_test(size=(120, 50)) as pilot:
            await pilot.pause()
            await pilot.click("#homebrew-copy")
            await pilot.pause()
            assert copied == [HOMEBREW_INSTALL_COMMAND]
            assert "Copied" in str(app.screen.query_one("#homebrew-status", Static).render())
            assert no_terminal == []
            assert app.results == []

    asyncio.run(run())


def test_visit_opens_brew_sh(
    monkeypatch: pytest.MonkeyPatch, no_terminal: list[bool]
) -> None:
    visited: list[str] = []
    monkeypatch.setattr(
        homebrew_setup_screen, "open_url", lambda url: visited.append(url) or True
    )

    async def run() -> None:
        app = _Host()
        async with app.run_test(size=(120, 50)) as pilot:
            await pilot.pause()
            await pilot.click("#homebrew-visit")
            await pilot.pause()
            assert visited == ["https://brew.sh"]
            assert app.results == []

    asyncio.run(run())


@pytest.mark.parametrize("how", ["escape", "cancel"])
def test_cancel_or_escape_opens_nothing(how: str, no_terminal: list[bool]) -> None:
    async def run() -> None:
        app = _Host()
        async with app.run_test(size=(120, 50)) as pilot:
            await pilot.pause()
            if how == "escape":
                await pilot.press("escape")
            else:
                await pilot.click("#homebrew-cancel")
            await _settle(pilot, lambda: bool(app.results))
            assert app.results == [False]
            assert no_terminal == []

    asyncio.run(run())
