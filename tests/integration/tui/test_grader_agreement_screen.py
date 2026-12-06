from __future__ import annotations

import asyncio

from textual.app import App
from textual.widgets import Static

from opengrader.core.analytics import GradedAnswer
from opengrader.tui.ui.screens import GraderAgreementScreen
from unit.tui.test_grader_agreement_screen import _answer, _report


class _Host(App):
    def __init__(self, report) -> None:
        self._report = report
        super().__init__()

    def on_mount(self) -> None:
        self.push_screen(GraderAgreementScreen(self._report))


def _rendered(screen) -> str:
    parts = []
    for widget in screen.query(Static):
        rendered = widget.render()
        parts.append(rendered.plain if hasattr(rendered, "plain") else str(rendered))
    return "\n".join(parts)


def _shared(actor: str, student: str, points: float) -> GradedAnswer:
    return GradedAnswer(
        actor=actor,
        student_key=student,
        question_id="q1",
        points_awarded=points,
        possible_points=10.0,
        answer_key="shared answer",
    )


def test_the_modal_lists_every_grader_and_their_pair() -> None:
    answers = []
    for index in range(4):
        answers.append(_answer("alice", f"s{index}", 9.0))
        answers.append(_answer("bob", f"s{index}", 5.0))
    app = _Host(_report(answers, min_pair_samples=4))

    async def run() -> None:
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            text = _rendered(app.screen)

        assert "PER GRADER" in text
        assert "alice" in text and "bob" in text
        assert "AGREEMENT — SAME STUDENTS' ANSWERS" in text

    asyncio.run(run())


def test_the_modal_prefers_the_stronger_overlap_basis() -> None:
    answers = []
    for index in range(3):
        answers.append(_shared("alice", f"s{index}", 9.0))
        answers.append(_shared("bob", f"s{index}", 5.0))
    report = _report(answers, min_pair_samples=3)
    assert report.same_work_pairs and report.same_answer_pairs
    app = _Host(report)

    async def run() -> None:
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            text = _rendered(app.screen)

        assert "SAME STUDENTS' ANSWERS" in text
        assert "SAME ANSWER, DIFFERENT STUDENTS" not in text

    asyncio.run(run())


def test_the_modal_falls_back_to_same_answer_overlap() -> None:
    answers = []
    for index in range(3):
        answers.append(_shared("alice", f"a{index}", 9.0))
        answers.append(_shared("bob", f"b{index}", 5.0))
    app = _Host(_report(answers, min_pair_samples=3))

    async def run() -> None:
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            text = _rendered(app.screen)

        assert "SAME ANSWER, DIFFERENT STUDENTS" in text

    asyncio.run(run())
