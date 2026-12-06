"""The layout assistant dialog (answer areas, where papers start, guessed
answers) and the places that open it. The core work is stubbed: these tests
are about what the dialog shows, the two-press confirms and the entry points."""

from __future__ import annotations

import asyncio
import shutil
from pathlib import Path

import pytest
from textual.app import App
from textual.widgets import Button, RichLog, Select, Static

import opengrader.tui.ui.screens.setup_screen as setup_screen
from opengrader.core.agent import AgentError
from opengrader.core.agent.class_state import ClassState
from opengrader.core.agent.common import LAYOUT_PROMPT
from opengrader.core.agent.layout import ApplyResult, LayoutFolder, LayoutFolderInfo, LayoutReview, Validation
from opengrader.core.pipeline import PipelineReport, StageOutcome, StageStatus
from opengrader.tui.tui import TuiApp
from opengrader.tui.ui.screens import layout_assistant_screen as module
from opengrader.tui.ui.screens.layout_assistant_screen import LayoutAssistantScreen
from opengrader.tui.ui.screens.setup_screen import SetupScreen
from opengrader.tui.ui.screens.split_review_screen import ASK_ASSISTANT, SplitReviewScreen

from .fakes import DEFAULT_IMAGE_PATH
from integration.tui import test_split_review_flow as flow
from integration.tui.test_split_review_flow import _drive, _has, _settle, _two_bad_places

_SIZE = (140, 45)


class _Host(App):
    def __init__(self, screen) -> None:  # noqa: ANN001
        super().__init__()
        self._screen = screen
        self.result: object = "unset"

    def on_mount(self) -> None:
        self.push_screen(self._screen, lambda result: setattr(self, "result", result))


def _text(screen) -> str:  # noqa: ANN001
    return "\n".join(line.text for line in screen.query_one("#layout-log", RichLog).lines)


@pytest.fixture()
def stubs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> dict:
    """Everything the dialog calls in the core, recorded."""
    calls: dict = {"prepare": [], "use": [], "delete": [], "copied": [], "folders": []}
    made = tmp_path / "class-ai-split"

    def prepare(purpose, class_folder, **options):  # noqa: ANN001, ANN003
        calls["prepare"].append((purpose, Path(class_folder), options))
        if calls.get("fail"):
            raise AgentError("No Tesseract: pages can't be checked.")
        made.mkdir(exist_ok=True)
        if "on_progress" in options:
            options["on_progress"](2, 4)
        return LayoutFolder(made, purpose, "abc123")

    def use(folder, class_folder=None, *, replace=False):  # noqa: ANN001
        calls["use"].append(Path(folder))
        if calls.get("deletes"):
            # The real `use_layout` removes the folder once it is applied.
            calls["folders"] = []
            shutil.rmtree(folder, ignore_errors=True)
            return ApplyResult(
                "Saved the split: 3 papers. The next run cuts the scan there. "
                "The folder with the page pictures was deleted.",
                deleted=True,
            )
        return ApplyResult("Saved the split: 3 papers. The next run cuts the scan there.")

    def delete(folder, class_folder):  # noqa: ANN001
        calls["delete"].append(Path(folder))
        calls["folders"] = []

    monkeypatch.setattr(module, "prepare_layout_folder", prepare)
    monkeypatch.setattr(module, "use_layout", use)
    monkeypatch.setattr(module, "delete_layout_folder", delete)
    monkeypatch.setattr(
        module,
        "review_layout",
        lambda folder, class_folder=None: LayoutReview(["Papers start at pages 1, 7, 13."], Validation()),
    )
    monkeypatch.setattr(
        module,
        "teacher_record",
        lambda class_folder, folder_id: {"teacher_notes": ["Checked against 34 roster names.", "2 pages stayed here."]},
    )
    monkeypatch.setattr(
        module,
        "layout_folders",
        lambda class_folder: [LayoutFolderInfo(p, "split", "abc123", "", "") for p in calls["folders"]],
    )
    monkeypatch.setattr(module, "client_instructions", lambda folder: "MCP SETUP TEXT")
    monkeypatch.setattr(module.clipboard, "copy_text", lambda _app, text: calls["copied"].append(text) or True)
    calls["made"] = made
    return calls


def test_make_shows_the_folder_and_what_was_checked(tmp_path: Path, stubs: dict) -> None:
    async def run() -> tuple[str, str, bool, list]:
        screen = LayoutAssistantScreen("split", tmp_path / "class")
        app = _Host(screen)
        async with app.run_test(size=_SIZE) as pilot:
            await pilot.pause()
            use_disabled = screen.query_one("#layout-use", Button).disabled
            await pilot.click("#layout-make")
            await _settle(pilot, lambda: "Made class-ai-split" in _text(screen))
            await pilot.click("#layout-copy-prompt")
            await pilot.click("#layout-copy-path")
            await pilot.click("#layout-copy-mcp")
            await asyncio.sleep(0.05)
            return _text(screen), str(screen.query_one("#layout-folder", Select).value), use_disabled, list(stubs["copied"])

    text, chosen, use_disabled_before, copied = asyncio.run(run())

    assert use_disabled_before is True
    assert Path(chosen) == stubs["made"]
    assert stubs["prepare"][0][0] == "split" and "on_progress" in stubs["prepare"][0][2]
    assert LAYOUT_PROMPT in copied and str(stubs["made"]) in copied and "MCP SETUP TEXT" in copied
    assert "MCP SETUP TEXT" in text


def test_the_notes_about_hidden_pages_are_shown(tmp_path: Path, stubs: dict) -> None:
    async def run() -> str:
        screen = LayoutAssistantScreen("split", tmp_path / "class")
        async with _Host(screen).run_test(size=_SIZE) as pilot:
            await pilot.pause()
            assert "Pages are checked on this computer first" in str(screen.query_one("#layout-privacy", Static).render())
            await pilot.click("#layout-make")
            await _settle(pilot, lambda: "Made class-ai-split" in _text(screen))
            return _text(screen)

    text = asyncio.run(run())
    assert "Checked against 34 roster names." in text and "2 pages stayed here." in text


def test_use_needs_two_presses_then_tells_the_caller(tmp_path: Path, stubs: dict) -> None:
    applied: list = []
    stubs["folders"] = [stubs["made"]]
    stubs["made"].mkdir(exist_ok=True)

    async def run() -> tuple[str, str, object]:
        screen = LayoutAssistantScreen("split", tmp_path / "class", on_applied=applied.append)
        app = _Host(screen)
        async with app.run_test(size=_SIZE) as pilot:
            await pilot.pause()
            await _settle(pilot, lambda: not screen.query_one("#layout-use", Button).disabled)
            await pilot.click("#layout-use")
            await _settle(pilot, lambda: "Papers start at pages" in _text(screen))
            first = (len(stubs["use"]), str(screen.query_one("#layout-use", Button).label))
            await asyncio.sleep(0.4)  # a Button ignores clicks while it flashes
            await pilot.click("#layout-use")
            await _settle(pilot, lambda: bool(applied))
            text = _text(screen)
            await pilot.click("#layout-close")
            await pilot.pause()
            return first, text, app.result

    first, text, result = asyncio.run(run())

    assert first == (0, "Use it? Press again")
    assert len(stubs["use"]) == 1 and len(applied) == 1
    assert "The next run cuts the scan there." in text
    assert result is applied[0]


def test_use_it_deletes_the_folder_and_the_screen_follows(tmp_path: Path, stubs: dict) -> None:
    stubs["deletes"] = True
    stubs["folders"] = [stubs["made"]]
    stubs["made"].mkdir(exist_ok=True)

    async def run() -> tuple[str, str, list[bool], object]:
        screen = LayoutAssistantScreen("split", tmp_path / "class")
        async with _Host(screen).run_test(size=_SIZE) as pilot:
            await pilot.pause()
            await _settle(pilot, lambda: not screen.query_one("#layout-use", Button).disabled)
            await pilot.click("#layout-use")
            await _settle(pilot, lambda: "Papers start at pages" in _text(screen))
            await asyncio.sleep(0.4)
            await pilot.click("#layout-use")
            await _settle(pilot, lambda: "was deleted" in _text(screen))
            await pilot.pause()
            disabled = [screen.query_one(f"#{i}", Button).disabled for i in module._NEEDS_FOLDER]
            # A second press has nothing to run on.
            await asyncio.sleep(0.4)
            await pilot.click("#layout-use")
            await pilot.pause()
            return _text(screen), str(screen.query_one("#layout-use", Button).label), disabled, len(stubs["use"])

    text, label, disabled, uses = asyncio.run(run())
    assert "The folder with the page pictures was deleted." in " ".join(text.split())
    assert all(disabled) and label == "Use it" and uses == 1 and not stubs["made"].exists()


def test_delete_needs_two_presses(tmp_path: Path, stubs: dict) -> None:
    stubs["folders"] = [stubs["made"]]
    stubs["made"].mkdir(exist_ok=True)

    async def run() -> int:
        screen = LayoutAssistantScreen("split", tmp_path / "class")
        async with _Host(screen).run_test(size=_SIZE) as pilot:
            await pilot.pause()
            await _settle(pilot, lambda: not screen.query_one("#layout-delete", Button).disabled)
            await pilot.click("#layout-delete")
            await pilot.pause()
            before = len(stubs["delete"])
            await asyncio.sleep(0.4)
            await pilot.click("#layout-delete")
            await _settle(pilot, lambda: bool(stubs["delete"]))
            return before

    assert asyncio.run(run()) == 0
    assert stubs["delete"] == [stubs["made"]]


def test_errors_appear_in_plain_words(tmp_path: Path, stubs: dict) -> None:
    stubs["fail"] = True

    async def run() -> str:
        screen = LayoutAssistantScreen("split", tmp_path / "class")
        async with _Host(screen).run_test(size=_SIZE) as pilot:
            await pilot.pause()
            await pilot.click("#layout-make")
            await _settle(pilot, lambda: "No folder was made" in _text(screen))
            return _text(screen)

    text = asyncio.run(run())
    assert "No Tesseract: pages can't be checked." in text and "Traceback" not in text


def test_dialog_fits_a_small_terminal(tmp_path: Path, stubs: dict) -> None:
    async def run() -> list[bool]:
        screen = LayoutAssistantScreen("split", tmp_path / "class")
        async with _Host(screen).run_test(size=(80, 24)) as pilot:
            await pilot.pause()
            await pilot.click("#layout-make")
            await _settle(pilot, lambda: "Made class-ai-split" in _text(screen))
            dialog = screen.query_one("#layout-dialog")
            inside = []
            for button in screen.query(Button):
                button.scroll_visible(animate=False)
                await pilot.pause()
                inside.append(dialog.region.contains_region(button.region))
            return inside

    assert all(asyncio.run(run()))


def test_the_split_review_button_asks_for_the_assistant(tmp_path: Path) -> None:
    split = tmp_path / "split"
    _two_bad_places(split)
    from opengrader.core.pages.split_review import pending_split_findings

    async def run() -> object:
        app = _Host(SplitReviewScreen(pending_split_findings(split), split))
        async with app.run_test(size=_SIZE) as pilot:
            await pilot.pause()
            await pilot.click("#split-review-assistant")
            await pilot.pause()
            return app.result

    assert asyncio.run(run()) == ASK_ASSISTANT


def test_split_review_assistant_applies_then_runs_again(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, stubs: dict) -> None:
    split = tmp_path / "cohort" / "split"
    _two_bad_places(split)
    stubs["folders"] = [stubs["made"]]
    stubs["made"].mkdir(exist_ok=True)

    def fake(calls: list):
        # With the plan accepted the scan is cut again, so the review is gone.
        def run(request, *, progress=None):  # noqa: ANN001
            calls.append(request)
            status = StageStatus.RAN if stubs["use"] else StageStatus.PAUSED
            detail = "" if stubs["use"] else "split-review:\n…"
            outcome = StageOutcome(stage="extract", status=status, message="x", detail=detail)
            return PipelineReport(stages=(outcome,), submissions_dir=request.submissions_dir, qa_file=request.qa_file)

        return run

    monkeypatch.setattr(flow, "_fake_pipeline", fake)

    async def answer(app, pilot) -> None:  # noqa: ANN001
        app.screen.query_one("#split-review-assistant").press()
        await _settle(pilot, lambda: isinstance(app.screen, LayoutAssistantScreen))
        screen = app.screen
        await _settle(pilot, lambda: not screen.query_one("#layout-use", Button).disabled)
        await pilot.click("#layout-use")
        await _settle(pilot, lambda: "Papers start at pages" in _text(screen))
        await asyncio.sleep(0.4)
        await pilot.click("#layout-use")
        await _settle(pilot, lambda: bool(stubs["use"]))
        await _settle(pilot, lambda: "next run cuts" in _text(screen))
        await pilot.click("#layout-close")

    calls, _seen = _drive(tmp_path, monkeypatch, answer)

    assert stubs["use"] == [stubs["made"]]
    assert len(calls) == 2  # the run, then the run again with the plan accepted
    assert stubs["prepare"] == []


def _starts_report(request) -> PipelineReport:  # noqa: ANN001
    outcome = StageOutcome(
        stage="split",
        status=StageStatus.PAUSED,
        message="can't tell where each paper starts",
        detail="split-starts:\nCan't tell where each student's paper starts in scan.pdf: no page numbers.",
    )
    return PipelineReport(stages=(outcome,), submissions_dir=request.submissions_dir, qa_file=request.qa_file)


def test_unclear_starts_offer_the_assistant_and_hide_the_tag(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, stubs: dict) -> None:
    def run_pipeline(request, *, progress=None):  # noqa: ANN001
        report = _starts_report(request)
        progress.stage_finish(report.stages[0])
        return report

    monkeypatch.setattr(setup_screen, "run_pipeline", run_pipeline)
    seen: dict = {}

    async def run() -> None:
        app = TuiApp(default_image_path=DEFAULT_IMAGE_PATH)
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            screen = app.query_one(SetupScreen)
            app.query_one("#pipe-scan").value = str(tmp_path / "scan.pdf")
            app.query_one("#pipe-out").value = str(tmp_path / "cohort")
            screen._run_pipeline()
            await app.workers.wait_for_complete()
            await _settle(pilot, lambda: _has(app, "#prepare-folder-pages"))
            seen["buttons"] = [str(b.label) for b in app.screen.query(Button)]
            seen["log"] = str(app.query_one("#pipe-stage-log", Static).render())
            app.screen.query_one("#prepare-folder-assistant").press()
            await _settle(pilot, lambda: isinstance(app.screen, LayoutAssistantScreen))
            seen["opened"] = isinstance(app.screen, LayoutAssistantScreen)
            seen["purpose"] = app.screen._purpose
            await pilot.click("#layout-close")
            await _settle(pilot, lambda: not isinstance(app.screen, LayoutAssistantScreen))

    asyncio.run(run())

    assert "Set pages per paper…" in seen["buttons"] and "Ask my AI assistant…" in seen["buttons"]
    assert "split-starts:" not in seen["log"] and "Can't tell where" in seen["log"]
    assert seen["opened"] and seen["purpose"] == "split"


def test_a_refused_plan_is_said_plainly(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def run_pipeline(request, *, progress=None):  # noqa: ANN001
        outcome = StageOutcome(
            stage="split",
            status=StageStatus.BLOCKED,
            message="a split plan was accepted, but these papers have already been read",
            detail="split-plan:\nCutting the scan again now would read new files over papers that may already be graded.",
        )
        progress.stage_finish(outcome)
        return PipelineReport(stages=(outcome,), submissions_dir=request.submissions_dir, qa_file=request.qa_file)

    monkeypatch.setattr(setup_screen, "run_pipeline", run_pipeline)
    notes: list[str] = []

    async def run() -> str:
        app = TuiApp(default_image_path=DEFAULT_IMAGE_PATH)
        monkeypatch.setattr(app, "notify", lambda message, **kw: notes.append(str(message)))
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            screen = app.query_one(SetupScreen)
            app.query_one("#pipe-scan").value = str(tmp_path / "scan.pdf")
            app.query_one("#pipe-out").value = str(tmp_path / "cohort")
            screen._run_pipeline()
            await app.workers.wait_for_complete()
            await _settle(pilot, lambda: any("may already be graded" in n for n in notes))
            return str(app.query_one("#pipe-stage-log", Static).render())

    log = asyncio.run(run())
    assert any("may already be graded" in note for note in notes) and "Fix the scan" not in " ".join(notes)
    assert "split-plan:" not in log


@pytest.mark.parametrize(
    ("state", "regions", "cuts"),
    [
        (ClassState(folder=Path("."), regions_job=True), True, False),
        (ClassState(folder=Path("."), guessed_papers=2), False, True),
        (ClassState(folder=Path(".")), False, False),
        (ClassState(folder=Path("."), regions_job=True, guessed_papers=2, workspace=Path(".")), False, False),
    ],
)
def test_the_card_offers_the_layout_jobs_only_when_they_fit(state, regions: bool, cuts: bool, monkeypatch: pytest.MonkeyPatch) -> None:  # noqa: ANN001
    monkeypatch.setattr(SetupScreen, "_assistant_state", lambda self: state)
    shown: dict = {}

    async def run() -> None:
        app = TuiApp(default_image_path=DEFAULT_IMAGE_PATH)
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            app.query_one(SetupScreen)._refresh_assistant_card()
            shown["regions"] = app.query_one("#run-assistant-regions", Button).display
            shown["cuts"] = app.query_one("#run-assistant-cuts", Button).display

    asyncio.run(run())
    assert (shown["regions"], shown["cuts"]) == (regions, cuts)


def test_split_assistant_is_told_which_section_paused(monkeypatch, tmp_path) -> None:
    """One scan per section: the paused section is passed on, so the assistant
    does not refuse with "say which with --section" (which the app cannot type)."""
    from types import SimpleNamespace

    from opengrader.core import pipeline
    from opengrader.tui.ui.screens.setup_screen import SetupScreen

    a = SimpleNamespace(section="Sec A", split_dir=tmp_path / "split" / "sec-a")
    b = SimpleNamespace(section="Sec B", split_dir=tmp_path / "split" / "sec-b")
    scans = {"Sec A": tmp_path / "sec-a.pdf", "Sec B": tmp_path / "sec-b.pdf"}
    monkeypatch.setattr(pipeline, "section_requests", lambda request: [a, b])
    monkeypatch.setattr(pipeline, "split_input_pdf", lambda item: scans[item.section])

    options = SetupScreen._split_section_options
    assert options(object(), split_dir=b.split_dir) == {"section": "Sec B"}
    assert options(object(), detail="Can't tell where each student's paper starts in sec-a.pdf: …") == {
        "section": "Sec A"
    }
    monkeypatch.setattr(pipeline, "section_requests", lambda request: [])
    assert options(object(), split_dir=a.split_dir) == {}


def test_the_card_offers_to_delete_old_unused_folders_with_two_presses(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    from opengrader.core.agent import layout as layout_module

    state = ClassState(folder=tmp_path, stale_folders=2)
    monkeypatch.setattr(SetupScreen, "_assistant_state", lambda self: state)
    infos = [LayoutFolderInfo(tmp_path / f"c-ai-split-{n}", "split", f"id{n}", "2020-01-01T00:00:00+00:00", "") for n in (1, 2)]
    monkeypatch.setattr(layout_module, "stale_layout_folders", lambda class_folder, **kw: infos)
    deleted: list[Path] = []
    monkeypatch.setattr(layout_module, "delete_layout_folder", lambda folder, class_folder: deleted.append(Path(folder)))
    seen: dict = {}

    async def run() -> None:
        app = TuiApp(default_image_path=DEFAULT_IMAGE_PATH)
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            screen = app.query_one(SetupScreen)
            screen._refresh_assistant_card()
            button = app.query_one("#run-assistant-delete-stale", Button)
            seen["note"] = str(app.query_one("#assistant-stale", Static).render())
            seen["shown"] = app.query_one("#assistant-stale-actions").display
            screen._assistant_delete_stale()
            seen["armed"] = str(button.label)
            seen["after_first"] = list(deleted)
            screen._assistant_delete_stale()
            await app.workers.wait_for_complete()
            await pilot.pause()
            seen["after_second"] = list(deleted)

    asyncio.run(run())
    assert "2 assistant folder(s) with page pictures unused for over a week" in seen["note"] and seen["shown"]
    assert seen["armed"] == "Delete them? Press again" and seen["after_first"] == []
    assert seen["after_second"] == [info.path for info in infos]


def test_the_card_hides_the_stale_note_when_there_is_nothing(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(SetupScreen, "_assistant_state", lambda self: ClassState(folder=Path(".")))
    seen: dict = {}

    async def run() -> None:
        app = TuiApp(default_image_path=DEFAULT_IMAGE_PATH)
        async with app.run_test(size=(120, 40)) as pilot:
            await pilot.pause()
            app.query_one(SetupScreen)._refresh_assistant_card()
            seen["shown"] = app.query_one("#assistant-stale-actions").display

    asyncio.run(run())
    assert seen["shown"] is False
