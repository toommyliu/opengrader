"""Shift+Q: an instructor approves or dismisses graders' change requests."""

from __future__ import annotations

import asyncio

from opengrader.tui.tui import TuiApp
from opengrader.tui.ui.screens.change_requests_screen import ChangeRequestsScreen

from unit.tui.fakes import DEFAULT_IMAGE_PATH
from unit.tui.test_change_requests_screen import _request


def test_approve_and_dismiss_send_the_decision_and_take_the_row_away() -> None:
    decided: list[tuple[int, bool]] = []
    seen: dict = {}

    async def run() -> None:
        app = TuiApp(default_image_path=DEFAULT_IMAGE_PATH)
        async with app.run_test(size=(140, 45)) as pilot:
            await pilot.pause()
            app.push_screen(ChangeRequestsScreen([_request(1), _request(2)], lambda rid, ok: decided.append((rid, ok))))
            await pilot.pause()
            app.screen.query_one("#request-approve-1").press()
            await app.workers.wait_for_complete()
            await pilot.pause()
            app.screen.query_one("#request-dismiss-2").press()
            await app.workers.wait_for_complete()
            await pilot.pause()
            seen["rows"] = len(app.screen.query(".request"))
            seen["intro"] = str(app.screen.query_one("#requests-intro").render())

    asyncio.run(run())

    assert decided == [(1, True), (2, False)]
    assert seen["rows"] == 0
    assert seen["intro"] == "No grader is waiting on a change."
