"""`BrowserHealth` — the Node/npm + build-freshness panel in Tools.

Every check here is monkeypatched: real `node`/`npm` live at `/opt/local/bin`
on this machine but must never actually run from a test.
"""

from __future__ import annotations

import asyncio
import threading

import pytest
from textual.app import App, ComposeResult
from textual.widgets import Button, Static

from opengrader.core import browser_app, homebrew
from opengrader.core.browser_app import ToolInfo, ToolStatus, WebBuildError
from opengrader.tui.ui.widgets.browser_health import BrowserHealth

NODE = ToolInfo(path="/opt/local/bin/node", version="v22.22.2")
NPM = ToolInfo(path="/opt/local/bin/npm", version="10.9.0")
BREW = "/opt/homebrew/bin/brew"


@pytest.fixture(autouse=True)
def _no_homebrew(monkeypatch: pytest.MonkeyPatch) -> None:
    """No Homebrew unless a test says so — whatever this machine has."""
    monkeypatch.setattr(homebrew, "find_homebrew", lambda: None)


class _Host(App):
    """Just the widget — the full `SetupScreen` is not needed for these."""

    def __init__(self, **kwargs) -> None:  # noqa: ANN003
        super().__init__()
        self._kwargs = kwargs

    def compose(self) -> ComposeResult:
        yield BrowserHealth(**self._kwargs)


async def _settle(pilot) -> None:  # noqa: ANN001
    for _ in range(50):
        await pilot.pause()
        await asyncio.sleep(0.01)


def _stub(
    monkeypatch: pytest.MonkeyPatch,
    *,
    node: ToolInfo | None = None,
    npm: ToolInfo | None = None,
    state: str = "missing",
    buildable: bool = True,
) -> None:
    monkeypatch.setattr(browser_app, "tool_status", lambda: ToolStatus(node=node, npm=npm))
    monkeypatch.setattr(browser_app, "web_dist_state", lambda source=None: state)
    monkeypatch.setattr(browser_app, "web_buildable", lambda source=None: buildable)


def _rows_text(app: App) -> str:
    return str(app.query_one("#browser-health-rows", Static).render())


async def _checked(app: App, extract):  # noqa: ANN001, ANN201
    """Runs `app`, waits for the initial check to settle, and reads `extract(app)`
    while the app is still mounted — a query after `run_test` exits finds nothing."""
    async with app.run_test(size=(80, 24)) as pilot:
        await _settle(pilot)
        await app.workers.wait_for_complete()
        await pilot.pause()
        return extract(app)


def test_a_hidden_panel_never_runs_a_check(monkeypatch: pytest.MonkeyPatch) -> None:
    def _boom_status() -> ToolStatus:
        raise AssertionError("tool_status ran while the panel was hidden")

    def _boom_state(source=None) -> str:  # noqa: ANN001
        raise AssertionError("web_dist_state ran while the panel was hidden")

    monkeypatch.setattr(browser_app, "tool_status", _boom_status)
    monkeypatch.setattr(browser_app, "web_dist_state", _boom_state)

    async def run() -> None:
        app = _Host(classes="hidden")
        async with app.run_test(size=(80, 24)) as pilot:
            await _settle(pilot)
            await app.workers.wait_for_complete()

    asyncio.run(run())  # no AssertionError means neither check ran


def test_a_shown_panel_checks_and_lists_node_and_npm(monkeypatch: pytest.MonkeyPatch) -> None:
    _stub(monkeypatch, node=NODE, npm=NPM, state="ready", buildable=True)

    text = asyncio.run(_checked(_Host(), _rows_text))
    assert "✓ Node.js v22.22.2" in text and "/opt/local/bin/node" in text
    assert "✓ npm 10.9.0" in text and "/opt/local/bin/npm" in text
    assert "up to date" in text


def test_missing_tools_are_reported_with_an_install_hint(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _stub(monkeypatch, node=None, npm=None, state="missing", buildable=True)

    text = asyncio.run(_checked(_Host(), _rows_text))
    assert "✗ Node.js not found" in text
    assert "✗ npm not found" in text
    assert "nodejs.org" in text
    assert "✗ Browser app not built yet" in text


def test_a_stale_build_is_reported_as_a_warning(monkeypatch: pytest.MonkeyPatch) -> None:
    _stub(monkeypatch, node=NODE, npm=NPM, state="stale", buildable=True)

    text = asyncio.run(_checked(_Host(), _rows_text))
    assert "⚠ Browser app is out of date" in text


def _build_button(app: App) -> Button:
    return app.query_one("#browser-build", Button)


def test_build_button_is_disabled_without_npm(monkeypatch: pytest.MonkeyPatch) -> None:
    _stub(monkeypatch, node=NODE, npm=None, state="missing", buildable=True)

    assert asyncio.run(_checked(_Host(), lambda app: _build_button(app).disabled))


def test_build_button_is_disabled_without_sources(monkeypatch: pytest.MonkeyPatch) -> None:
    _stub(monkeypatch, node=NODE, npm=NPM, state="missing", buildable=False)

    assert asyncio.run(_checked(_Host(), lambda app: _build_button(app).disabled))


def test_build_button_offers_rebuild_once_ready(monkeypatch: pytest.MonkeyPatch) -> None:
    _stub(monkeypatch, node=NODE, npm=NPM, state="ready", buildable=True)

    disabled, label = asyncio.run(
        _checked(_Host(), lambda app: (_build_button(app).disabled, str(_build_button(app).label)))
    )
    assert not disabled
    assert "Rebuild" in label


def test_check_again_reruns_the_checks(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = {"n": 0}

    def _status() -> ToolStatus:
        calls["n"] += 1
        return ToolStatus(node=NODE, npm=NPM)

    monkeypatch.setattr(browser_app, "tool_status", _status)
    monkeypatch.setattr(browser_app, "web_dist_state", lambda source=None: "ready")
    monkeypatch.setattr(browser_app, "web_buildable", lambda source=None: True)

    async def run() -> int:
        app = _Host()
        async with app.run_test(size=(80, 24)) as pilot:
            await _settle(pilot)
            await app.workers.wait_for_complete()
            await pilot.pause()
            app.query_one("#browser-check", Button).press()
            await _settle(pilot)
            await app.workers.wait_for_complete()
            await pilot.pause()
            return calls["n"]

    assert asyncio.run(run()) >= 2


def test_set_enabled_shows_the_panel_and_checks_once(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _stub(monkeypatch, node=NODE, npm=NPM, state="ready", buildable=True)

    async def run() -> tuple[bool, bool]:
        app = _Host(classes="hidden")
        async with app.run_test(size=(80, 24)) as pilot:
            await _settle(pilot)
            widget = app.query_one(BrowserHealth)
            hidden_before = widget.has_class("hidden")
            widget.set_enabled(True)
            await _settle(pilot)
            await app.workers.wait_for_complete()
            await pilot.pause()
            return hidden_before, widget.has_class("hidden")

    hidden_before, hidden_after = asyncio.run(run())
    assert hidden_before and not hidden_after


def test_pressing_build_runs_build_web_and_refreshes_the_panel(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    state = {"value": "missing"}
    monkeypatch.setattr(
        browser_app, "tool_status", lambda: ToolStatus(node=NODE, npm=NPM)
    )
    monkeypatch.setattr(browser_app, "web_dist_state", lambda source=None: state["value"])
    monkeypatch.setattr(browser_app, "web_buildable", lambda source=None: True)
    built = {"n": 0}

    def _build(source=None, *, on_line=None, log=None):  # noqa: ANN001, ANN202
        built["n"] += 1
        state["value"] = "ready"

    monkeypatch.setattr(browser_app, "build_web", _build)

    async def run() -> tuple[int, str]:
        app = _Host()
        async with app.run_test(size=(80, 24)) as pilot:
            await _settle(pilot)
            await app.workers.wait_for_complete()
            await pilot.pause()
            app.query_one("#browser-build", Button).press()
            await _settle(pilot)
            await app.workers.wait_for_complete()
            await pilot.pause()
            return built["n"], _rows_text(app)

    count, text = asyncio.run(run())
    assert count == 1
    assert "up to date" in text


# -- installing Node.js ----------------------------------------------


def _install_button(app: App) -> Button:
    return app.query_one("#browser-install-tools", Button)


def _error_box(app: App) -> Static:
    return app.query_one("#browser-health-error", Static)


def test_no_install_button_without_homebrew(monkeypatch: pytest.MonkeyPatch) -> None:
    _stub(monkeypatch, node=None, npm=None)

    shown, text = asyncio.run(
        _checked(_Host(), lambda app: (_install_button(app).display, _rows_text(app)))
    )
    assert shown is False
    assert "press Install" not in text


def test_no_install_button_when_nothing_is_missing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _stub(monkeypatch, node=NODE, npm=NPM, state="ready")
    monkeypatch.setattr(homebrew, "find_homebrew", lambda: BREW)

    assert asyncio.run(_checked(_Host(), lambda app: _install_button(app).display)) is False


def test_missing_tools_with_homebrew_offer_to_install_them(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _stub(monkeypatch, node=NODE, npm=None)
    monkeypatch.setattr(homebrew, "find_homebrew", lambda: BREW)
    monkeypatch.setattr(
        browser_app, "install_tools", lambda *a, **k: pytest.fail("installed unasked")
    )

    shown, disabled, text = asyncio.run(
        _checked(
            _Host(),
            lambda app: (
                _install_button(app).display,
                _install_button(app).disabled,
                _rows_text(app),
            ),
        )
    )
    assert shown is True and not disabled
    assert "press Install Node.js" in text


def test_pressing_install_installs_and_enables_the_build(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    tools = {"status": ToolStatus(node=None, npm=None)}
    monkeypatch.setattr(browser_app, "tool_status", lambda: tools["status"])
    monkeypatch.setattr(browser_app, "web_dist_state", lambda source=None: "missing")
    monkeypatch.setattr(browser_app, "web_buildable", lambda source=None: True)
    monkeypatch.setattr(homebrew, "find_homebrew", lambda: BREW)
    installs: list[str] = []

    def _install(brew, *, on_line=None, on_start=None):  # noqa: ANN001, ANN202
        installs.append(brew)
        on_line("==> Pouring node")
        tools["status"] = ToolStatus(node=NODE, npm=NPM)

    monkeypatch.setattr(browser_app, "install_tools", _install)

    async def run() -> tuple[bool, bool, str]:
        app = _Host()
        async with app.run_test(size=(80, 24)) as pilot:
            await _settle(pilot)
            await app.workers.wait_for_complete()
            await pilot.pause()
            assert _build_button(app).disabled
            _install_button(app).press()
            await _settle(pilot)
            await app.workers.wait_for_complete()
            await pilot.pause()
            return (
                _install_button(app).display,
                _build_button(app).disabled,
                _rows_text(app),
            )

    install_shown, build_disabled, text = asyncio.run(run())
    assert installs == [BREW]
    assert install_shown is False
    assert not build_disabled
    assert "✓ Node.js" in text and "✓ npm" in text


def test_a_failed_install_says_why_and_can_be_retried(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _stub(monkeypatch, node=None, npm=None)
    monkeypatch.setattr(homebrew, "find_homebrew", lambda: BREW)

    def _install(brew, *, on_line=None, on_start=None):  # noqa: ANN001, ANN202
        raise WebBuildError("Node.js was not installed.", "Error: no bottle")

    monkeypatch.setattr(browser_app, "install_tools", _install)
    notices: list[tuple[str, str]] = []

    async def run() -> tuple[bool, bool]:
        app = _Host()
        async with app.run_test(size=(80, 24)) as pilot:
            await _settle(pilot)
            await app.workers.wait_for_complete()
            await pilot.pause()
            monkeypatch.setattr(
                app,
                "notify",
                lambda message, **kw: notices.append((str(message), kw.get("severity", ""))),
            )
            _install_button(app).press()
            await _settle(pilot)
            await app.workers.wait_for_complete()
            await pilot.pause()
            return (
                _install_button(app).display,
                _install_button(app).disabled,
                _error_box(app).display,
                str(_error_box(app).render()),
            )

    shown, disabled, error_shown, error_text = asyncio.run(run())
    assert shown is True and not disabled
    assert notices and notices[-1][1] == "error"
    assert "was not installed" in notices[-1][0] and "no bottle" in notices[-1][0]
    # The notification goes away; the panel keeps what it said.
    assert error_shown is True
    assert "was not installed" in error_text and "no bottle" in error_text


def test_the_kept_error_goes_once_a_retry_works(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    tools = {"status": ToolStatus(node=None, npm=None)}
    monkeypatch.setattr(browser_app, "tool_status", lambda: tools["status"])
    monkeypatch.setattr(browser_app, "web_dist_state", lambda source=None: "missing")
    monkeypatch.setattr(browser_app, "web_buildable", lambda source=None: True)
    monkeypatch.setattr(homebrew, "find_homebrew", lambda: BREW)
    presses = {"n": 0}

    def _install(brew, *, on_line=None, on_start=None):  # noqa: ANN001, ANN202
        presses["n"] += 1
        if presses["n"] == 1:
            tools["status"] = ToolStatus(node=None, npm=NPM)
            raise WebBuildError("Node.js was not installed.", "Error: no bottle")
        tools["status"] = ToolStatus(node=NODE, npm=NPM)

    monkeypatch.setattr(browser_app, "install_tools", _install)

    async def run() -> tuple[bool, bool, bool]:
        app = _Host()
        async with app.run_test(size=(80, 24)) as pilot:
            await _settle(pilot)
            await app.workers.wait_for_complete()
            await pilot.pause()
            _install_button(app).press()
            await _settle(pilot)
            await app.workers.wait_for_complete()
            await pilot.pause()
            after_failure = _error_box(app).display
            _install_button(app).press()
            await _settle(pilot)
            await app.workers.wait_for_complete()
            await pilot.pause()
            return after_failure, _error_box(app).display, _install_button(app).display

    after_failure, after_retry, install_shown = asyncio.run(run())
    assert after_failure is True
    assert after_retry is False and install_shown is False


def test_a_failed_build_stays_written_in_the_panel(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _stub(monkeypatch, node=NODE, npm=NPM)

    def _build(source=None, *, on_line=None, log=None):  # noqa: ANN001, ANN202
        raise WebBuildError("Installing packages failed (exit 1).", "npm error network")

    monkeypatch.setattr(browser_app, "build_web", _build)

    async def run() -> tuple[bool, str]:
        app = _Host()
        async with app.run_test(size=(80, 24)) as pilot:
            await _settle(pilot)
            await app.workers.wait_for_complete()
            await pilot.pause()
            monkeypatch.setattr(app, "notify", lambda message, **kw: None)
            _build_button(app).press()
            await _settle(pilot)
            await app.workers.wait_for_complete()
            await pilot.pause()
            return _error_box(app).display, str(_error_box(app).render())

    shown, text = asyncio.run(run())
    assert shown is True
    assert "Installing packages failed" in text and "npm error network" in text


def test_quitting_stops_a_running_install(monkeypatch: pytest.MonkeyPatch) -> None:
    _stub(monkeypatch, node=None, npm=None)
    monkeypatch.setattr(homebrew, "find_homebrew", lambda: BREW)
    release = threading.Event()

    class _Process:
        terminated = False

        def poll(self) -> None:
            return None

        def terminate(self) -> None:
            self.terminated = True
            release.set()

    process = _Process()

    def _install(brew, *, on_line=None, on_start=None):  # noqa: ANN001, ANN202
        on_start(process)
        release.wait(timeout=10)
        raise WebBuildError("stopped")

    monkeypatch.setattr(browser_app, "install_tools", _install)

    async def run() -> None:
        app = _Host()
        async with app.run_test(size=(80, 24)) as pilot:
            await _settle(pilot)
            await app.workers.wait_for_complete()
            await pilot.pause()
            _install_button(app).press()
            for _ in range(200):
                if app.query_one(BrowserHealth)._install_process is not None:
                    break
                await pilot.pause()
                await asyncio.sleep(0.01)

    try:
        asyncio.run(run())
    finally:
        release.set()
    assert process.terminated


# --- Set up Homebrew… ---------------------------------------------------------


def _setup_button(app: App) -> Button:
    return app.query_one("#browser-setup-homebrew", Button)


@pytest.mark.parametrize(
    ("platform", "brew", "npm", "shown"),
    [
        ("darwin", None, None, True),
        ("darwin", BREW, None, False),
        ("darwin", None, NPM, False),
        ("linux", None, None, False),
    ],
)
def test_set_up_homebrew_is_offered_only_on_a_mac_missing_both(
    monkeypatch: pytest.MonkeyPatch,
    platform: str,
    brew: str | None,
    npm: ToolInfo | None,
    shown: bool,
) -> None:
    from opengrader.tui.ui.widgets import browser_health

    _stub(monkeypatch, node=NODE if npm else None, npm=npm)
    monkeypatch.setattr(homebrew, "find_homebrew", lambda: brew)
    monkeypatch.setattr(browser_health.sys, "platform", platform)

    displayed, text = asyncio.run(
        _checked(_Host(), lambda app: (_setup_button(app).display, _rows_text(app)))
    )
    assert displayed is shown
    assert ("Press Set up Homebrew… below" in " ".join(text.split())) is shown


def test_set_up_homebrew_opens_the_dialog_and_says_what_next(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from opengrader.tui.ui.screens import homebrew_setup_screen
    from opengrader.tui.ui.screens.homebrew_setup_screen import HomebrewSetupScreen
    from opengrader.tui.ui.widgets import browser_health

    _stub(monkeypatch, node=None, npm=None)
    monkeypatch.setattr(browser_health.sys, "platform", "darwin")
    opened: list[bool] = []
    monkeypatch.setattr(
        homebrew_setup_screen, "open_installer_in_terminal", lambda: opened.append(True)
    )

    async def run() -> None:
        app = _Host()
        async with app.run_test(size=(120, 50)) as pilot:
            await _settle(pilot)
            await app.workers.wait_for_complete()
            await pilot.pause()
            assert browser_health.HOMEBREW_HANDOFF not in _rows_text(app)

            await pilot.click("#browser-setup-homebrew")
            await _settle(pilot)
            assert isinstance(app.screen, HomebrewSetupScreen)
            assert opened == []

            await pilot.click("#homebrew-open")
            await _settle(pilot)
            assert opened == [True]
            assert not isinstance(app.screen, HomebrewSetupScreen)
            text = " ".join(_rows_text(app).split())
            assert browser_health.HOMEBREW_HANDOFF in text

    asyncio.run(run())


@pytest.mark.parametrize(("platform", "shown"), [("darwin", True), ("linux", False)])
def test_the_build_dialog_points_a_mac_at_set_up_homebrew(
    monkeypatch: pytest.MonkeyPatch, platform: str, shown: bool
) -> None:
    from opengrader.tui.ui.screens import browser_build_screen
    from opengrader.tui.ui.screens.browser_build_screen import BrowserBuildScreen

    monkeypatch.setattr(browser_build_screen.sys, "platform", platform)

    class _BuildHost(App):
        def on_mount(self) -> None:
            self.push_screen(BrowserBuildScreen(can_build=False))

    async def run() -> bool:
        app = _BuildHost()
        async with app.run_test(size=(100, 30)) as pilot:
            await pilot.pause()
            return bool(app.screen.query("#bb-homebrew-hint"))

    assert asyncio.run(run()) is shown
