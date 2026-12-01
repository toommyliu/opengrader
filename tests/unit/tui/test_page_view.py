import asyncio
from pathlib import Path

import fitz
import pytest
from textual.widgets import Button, Label

from opengrader.tui.tui import TuiApp
from opengrader.tui.ui.widgets.response_viewer import ResponseViewer

QA = """---
title: Quiz
---

- (10 points) Convert.
  - **Rubric**
    - Correct (+0)
    - Partially Correct (-5)
    - Incorrect (-10)
"""

SUBMISSION = """---
student_name: "Ann Lee"
student_id: "1"
course_code: "CMPE"
assignment_title: "Quiz"
assignment_version: ""
source_pdf: "../split-submissions/student.pdf"
student_score: ""
---

- q1:
  - Question type: Free Response
  - Prompt: Convert.
  - Response image: ![q1 response](responses/q1.png)
  - Source segments: [{"page":1,"bbox":[0.2,0.3,0.5,0.2]}]
  - Response text:
  - Possible points:
  - Points:
  - Analysis:
"""

async def _settle(pilot) -> None:
    """Let a whole-page render worker finish and its result land."""
    await pilot.pause()
    await pilot.app.workers.wait_for_complete()
    await pilot.pause()



@pytest.fixture
def workspace(tmp_path: Path):
    (tmp_path / "qa.md").write_text(QA)

    split_dir = tmp_path / "split-submissions"
    split_dir.mkdir()
    doc = fitz.open()
    for _ in range(3):
        doc.new_page(width=300, height=400)
    doc.save(split_dir / "student.pdf")
    doc.close()

    submissions = tmp_path / "student-submissions"
    responses = submissions / "responses"
    responses.mkdir(parents=True)
    (submissions / "student.submission.md").write_text(SUBMISSION)
    from PIL import Image

    Image.new("RGB", (120, 60), "white").save(responses / "q1.png")
    return tmp_path / "qa.md", submissions


def _app(workspace) -> TuiApp:
    qa_file, submissions = workspace
    return TuiApp(qa_file_path=qa_file, submissions_path=submissions)


async def _open_grade_screen(app: TuiApp, pilot) -> None:
    await _settle(pilot)
    await pilot.press("enter")
    await _settle(pilot)


def _viewer_name(app: TuiApp) -> str:
    viewer = app.get_grade_screen().query_one("#response-viewer", ResponseViewer)
    return Path(viewer.image_path).name


async def _test_w_walks_crop_then_source_page_then_extra_pages(workspace) -> None:
    app = _app(workspace)
    async with app.run_test(size=(140, 45)) as pilot:
        await _open_grade_screen(app, pilot)
        crop = _viewer_name(app)
        assert crop == "q1.png"

        seen = []
        for _ in range(3):
            await pilot.press("w")
            await _settle(pilot)
            seen.append(_viewer_name(app))
        assert seen == [
            "student-q1-p1-anon.png",
            "student-q1-p2-anon.png",
            "student-q1-p3-anon.png",
        ]

        await pilot.press("w")
        await _settle(pilot)
        assert _viewer_name(app) == crop


async def _test_shift_w_walks_backwards(workspace) -> None:
    app = _app(workspace)
    async with app.run_test(size=(140, 45)) as pilot:
        await _open_grade_screen(app, pilot)
        await pilot.press("W")
        await _settle(pilot)
        assert _viewer_name(app) == "student-q1-p3-anon.png"
        await pilot.press("W")
        await _settle(pilot)
        assert _viewer_name(app) == "student-q1-p2-anon.png"


async def _test_indicator_distinguishes_source_and_extra_pages(workspace) -> None:
    app = _app(workspace)
    async with app.run_test(size=(140, 45)) as pilot:
        await _open_grade_screen(app, pilot)
        screen = app.get_grade_screen()
        indicator = screen.query_one("#question-page-indicator", Label)
        assert indicator.display is False

        await pilot.press("w")
        await _settle(pilot)
        assert indicator.display is True
        assert "answer region highlighted" in str(indicator.render())

        await pilot.press("w")
        await _settle(pilot)
        assert "extra work page" in str(indicator.render())

        await pilot.press("w")
        await pilot.press("w")
        await _settle(pilot)
        assert indicator.display is False


async def _test_toggle_button_jumps_to_the_first_page_and_back(workspace) -> None:
    app = _app(workspace)
    async with app.run_test(size=(140, 45)) as pilot:
        await _open_grade_screen(app, pilot)
        toggle = app.get_grade_screen().query_one("#question-page-toggle", Button)
        assert toggle.display is True

        await pilot.click("#question-page-toggle")
        await _settle(pilot)
        assert _viewer_name(app) == "student-q1-p1-anon.png"
        assert "answer crop" in str(toggle.label)

        await pilot.click("#question-page-toggle")
        await _settle(pilot)
        assert _viewer_name(app) == "q1.png"
        assert "whole page" in str(toggle.label)


async def _test_external_viewer_opens_the_page_that_is_showing(workspace) -> None:
    app = _app(workspace)
    async with app.run_test(size=(140, 45)) as pilot:
        await _open_grade_screen(app, pilot)
        await pilot.press("w")
        await _settle(pilot)

        opened: list[str] = []
        viewer = app.get_grade_screen().query_one("#response-viewer", ResponseViewer)
        import opengrader.tui.ui.widgets.response_viewer as module

        original = module.open_in_external_viewer
        module.open_in_external_viewer = lambda path: opened.append(path) or Path(path).name
        try:
            viewer.open_externally()
        finally:
            module.open_in_external_viewer = original

        assert Path(opened[0]).name == "student-q1-p1-anon.png"


async def _test_changing_question_returns_to_the_crop(workspace, tmp_path: Path) -> None:
    qa_file, submissions = workspace
    qa_file.write_text(
        QA
        + "\n- (10 points) Explain.\n  - **Rubric**\n    - Correct (+0)\n"
        "    - Partially Correct (-5)\n    - Incorrect (-10)\n"
    )
    md = submissions / "student.submission.md"
    md.write_text(
        md.read_text()
        + "\n- q2:\n"
        "  - Question type: Free Response\n"
        "  - Prompt: Explain.\n"
        "  - Response image: \n"
        '  - Source segments: [{"page":2,"bbox":[0.1,0.1,0.4,0.2]}]\n'
        "  - Response text: \n"
        "  - Possible points: \n"
        "  - Points: \n"
        "  - Analysis: \n"
    )

    app = TuiApp(qa_file_path=qa_file, submissions_path=submissions)
    async with app.run_test(size=(140, 45)) as pilot:
        await _open_grade_screen(app, pilot)
        await pilot.press("w")
        await _settle(pilot)
        assert _viewer_name(app) == "student-q1-p1-anon.png"

        await pilot.press("j")
        await _settle(pilot)
        assert app.workflow_state.grading_run.current_question.question_id == "q2"
        assert app.get_grade_screen()._page_view_index is None


async def _test_toggle_hidden_when_there_is_no_source_pdf(tmp_path: Path) -> None:
    (tmp_path / "qa.md").write_text(QA)
    submissions = tmp_path / "student-submissions"
    submissions.mkdir()
    (submissions / "student.submission.md").write_text(
        SUBMISSION.replace("../split-submissions/student.pdf", "../missing.pdf")
    )

    app = TuiApp(qa_file_path=tmp_path / "qa.md", submissions_path=submissions)
    async with app.run_test(size=(140, 45)) as pilot:
        await _open_grade_screen(app, pilot)
        screen = app.get_grade_screen()
        assert screen.query_one("#question-page-toggle", Button).display is False

        await pilot.press("w")
        await _settle(pilot)
        assert screen._page_view_index is None


def test_w_walks_crop_then_source_page_then_extra_pages(workspace) -> None:
    asyncio.run(_test_w_walks_crop_then_source_page_then_extra_pages(workspace))


def test_shift_w_walks_backwards(workspace) -> None:
    asyncio.run(_test_shift_w_walks_backwards(workspace))


def test_indicator_distinguishes_source_and_extra_pages(workspace) -> None:
    asyncio.run(_test_indicator_distinguishes_source_and_extra_pages(workspace))


def test_toggle_button_jumps_to_the_first_page_and_back(workspace) -> None:
    asyncio.run(_test_toggle_button_jumps_to_the_first_page_and_back(workspace))


def test_external_viewer_opens_the_page_that_is_showing(workspace) -> None:
    asyncio.run(_test_external_viewer_opens_the_page_that_is_showing(workspace))


def test_changing_question_returns_to_the_crop(workspace, tmp_path: Path) -> None:
    asyncio.run(_test_changing_question_returns_to_the_crop(workspace, tmp_path))


def test_toggle_hidden_when_there_is_no_source_pdf(tmp_path: Path) -> None:
    asyncio.run(_test_toggle_hidden_when_there_is_no_source_pdf(tmp_path))


async def _test_question_card_buttons_are_outline_buttons(workspace) -> None:
    from opengrader.tui.ui import button_roles

    app = _app(workspace)
    async with app.run_test(size=(140, 45)) as pilot:
        await _open_grade_screen(app, pilot)
        screen = app.get_grade_screen()
        card = screen.query_one("#sidebar-quadrant-question")
        buttons = list(card.query(Button))
        assert buttons
        assert all(b.has_class(button_roles.OUTLINE) and not b.compact for b in buttons)
        assert card.query_one("#question-page-toggle", Button).has_class(
            button_roles.OPEN
        )
        assert card.query_one("#transcription-save", Button).has_class(
            button_roles.LAUNCH
        )
        # The rubric's buttons stay one line, beside each rubric option.
        rubric = screen.query_one("#sidebar-quadrant-rubric")
        assert all(b.compact for b in rubric.query(Button))


def test_question_card_buttons_are_outline_buttons(workspace) -> None:
    asyncio.run(_test_question_card_buttons_are_outline_buttons(workspace))


# -- the render runs off the UI thread --------------------------------------------


def _two_questions(workspace) -> None:
    qa_file, submissions = workspace
    qa_file.write_text(
        QA
        + "\n- (10 points) Explain.\n  - **Rubric**\n    - Correct (+0)\n"
        "    - Partially Correct (-5)\n    - Incorrect (-10)\n"
    )
    md = submissions / "student.submission.md"
    md.write_text(
        md.read_text()
        + "\n- q2:\n  - Question type: Free Response\n  - Prompt: Explain.\n"
        "  - Response image: \n"
        '  - Source segments: [{"page":2,"bbox":[0.1,0.1,0.4,0.2]}]\n'
        "  - Response text: \n  - Possible points: \n  - Points: \n  - Analysis: \n"
    )


def _slow_render(monkeypatch):
    """Make every whole-page render wait for the returned event."""
    import threading

    from opengrader.tui import page_render
    from opengrader.tui.ui.screens import grade_screen

    gate = threading.Event()
    real = page_render.render_page_context_png

    def slow(*args, **kwargs):
        gate.wait(10)
        return real(*args, **kwargs)

    monkeypatch.setattr(grade_screen, "render_page_context_png", slow)
    return gate


async def _test_ui_stays_responsive_while_a_page_renders(workspace, monkeypatch):
    gate = _slow_render(monkeypatch)
    _two_questions(workspace)
    app = _app(workspace)
    async with app.run_test(size=(140, 45)) as pilot:
        await _open_grade_screen(app, pilot)
        screen = app.get_grade_screen()
        indicator = screen.query_one("#question-page-indicator", Label)

        await pilot.press("w")
        await pilot.pause()
        assert indicator.display is True
        assert "Hiding the name and ID on page 1" in str(indicator.render())
        # The raw page is never shown while the anonymous one renders.
        assert _viewer_name(app) == "q1.png"

        # Keys still work: the grader can zoom while waiting.
        before = screen._zoom_fraction
        await pilot.press("=")
        await pilot.pause()
        assert screen._zoom_fraction != before or screen._zoom_at_limit

        gate.set()
        await _settle(pilot)
        assert _viewer_name(app) == "student-q1-p1-anon.png"
        assert "identity redacted" in str(indicator.render()) or "page 1" in str(
            indicator.render()
        ).lower()


async def _test_stale_render_is_dropped_after_moving_on(workspace, monkeypatch):
    gate = _slow_render(monkeypatch)
    _two_questions(workspace)
    app = _app(workspace)
    async with app.run_test(size=(140, 45)) as pilot:
        await _open_grade_screen(app, pilot)
        await pilot.press("w")
        await pilot.pause()
        await pilot.press("j")
        await pilot.pause()
        assert app.workflow_state.grading_run.current_question.question_id == "q2"
        gate.set()
        await _settle(pilot)
        screen = app.get_grade_screen()
        assert screen._page_view_index is None
        assert "-p1" not in _viewer_name(app)
        assert screen.query_one("#question-page-indicator", Label).display is False


async def _test_stale_render_is_dropped_after_second_w(workspace, monkeypatch):
    gate = _slow_render(monkeypatch)
    app = _app(workspace)
    async with app.run_test(size=(140, 45)) as pilot:
        await _open_grade_screen(app, pilot)
        await pilot.press("w")
        await pilot.pause()
        await pilot.press("w")
        await pilot.pause()
        gate.set()
        await _settle(pilot)
        assert _viewer_name(app) == "student-q1-p2-anon.png"


async def _test_teacher_toggle_never_leaves_a_raw_page_or_stale_result(
    workspace, monkeypatch
):
    _two_questions(workspace)
    app = _app(workspace)
    async with app.run_test(size=(140, 45)) as pilot:
        await _open_grade_screen(app, pilot)
        await pilot.press("t")  # teacher mode on: unredacted pages
        await _settle(pilot)
        await pilot.press("w")
        await _settle(pilot)
        assert _viewer_name(app) == "student-q1-p1.png"

        gate = _slow_render(monkeypatch)
        await pilot.press("t")  # back to anonymous; page 1 must be re-rendered
        await pilot.pause()
        assert not _viewer_name(app).endswith("p1.png")  # raw page not kept
        gate.set()
        await _settle(pilot)
        assert _viewer_name(app) == "student-q1-p1-anon.png"

        gate.clear()
        await pilot.press("W")
        await pilot.pause()
        await pilot.press("t")  # teacher mode while the anonymous page renders
        await pilot.pause()
        gate.set()
        await _settle(pilot)
        assert app.workflow_state.teacher_mode is True
        assert not _viewer_name(app).endswith("-anon.png")


def test_ui_stays_responsive_while_a_page_renders(workspace, monkeypatch) -> None:
    asyncio.run(_test_ui_stays_responsive_while_a_page_renders(workspace, monkeypatch))


def test_stale_render_is_dropped_after_moving_on(workspace, monkeypatch) -> None:
    asyncio.run(_test_stale_render_is_dropped_after_moving_on(workspace, monkeypatch))


def test_stale_render_is_dropped_after_second_w(workspace, monkeypatch) -> None:
    asyncio.run(_test_stale_render_is_dropped_after_second_w(workspace, monkeypatch))


def test_teacher_toggle_never_leaves_a_raw_page_or_stale_result(
    workspace, monkeypatch
) -> None:
    asyncio.run(
        _test_teacher_toggle_never_leaves_a_raw_page_or_stale_result(
            workspace, monkeypatch
        )
    )
