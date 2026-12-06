"""A paper whose version cannot be told waits in the review queue (R) for a
person to pick it; until then the grading app will not save a grade on it."""

from __future__ import annotations

import asyncio


from opengrader.core.submissions import (
    load_student_submission_markdown,
)
from opengrader.tui.tui import TuiApp
from opengrader.tui.ui.screens import AssignVersionScreen

from unit.tui.fakes import DEFAULT_IMAGE_PATH
from unit.tui.test_version_unknown import provider


def test_the_review_queue_asks_which_version_and_sets_it(provider, tmp_path) -> None:
    async def run() -> tuple[tuple[str, ...], str | None]:
        app = TuiApp(default_image_path=DEFAULT_IMAGE_PATH, data_provider=provider)
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            item = next(i for i in provider.build_review_items() if i.is_version_flag)
            app._on_review_target_chosen(item)
            await pilot.pause()
            screen = app.screen
            assert isinstance(screen, AssignVersionScreen)
            offered = tuple(row.version for row in screen.query("#version-list ListItem"))
            screen.dismiss("B")
            await pilot.pause()
            await pilot.pause()
        path = tmp_path / "submissions" / "ada" / "ada.submission.md"
        return offered, load_student_submission_markdown(path).assignment_version

    offered, saved = asyncio.run(run())

    assert offered == ("A", "B")
    assert saved == "B"
