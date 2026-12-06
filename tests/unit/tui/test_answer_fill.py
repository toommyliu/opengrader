"""Adding the answers to an answer key from a form, and the draft offer on
Run Pipeline."""

from __future__ import annotations

import sys

import pytest

import opengrader.tui.ui.screens.answer_fill_screen as answer_fill_screen
from opengrader.tui import external_viewer


# --- the same draft offer from Run Pipeline ----------------------------------


# --- the plain-text editor ---------------------------------------------------


@pytest.mark.parametrize(
    "platform, expected",
    [
        ("darwin", ["open", "-t", "/class/qa.md"]),
        ("win32", ["notepad", "/class/qa.md"]),
        ("linux", ["xdg-open", "/class/qa.md"]),
    ],
)
def test_an_answer_key_opens_in_the_plain_text_editor_on_every_system(monkeypatch, platform, expected) -> None:  # noqa: ANN001
    monkeypatch.setattr(sys, "platform", platform)

    assert external_viewer.text_editor_command("/class/qa.md") == expected


def test_opening_a_file_that_is_not_there_is_an_error_not_a_blank_editor(tmp_path) -> None:  # noqa: ANN001
    with pytest.raises(external_viewer.ExternalViewerError):
        external_viewer.open_in_text_editor(tmp_path / "qa.md")


# --- Suggest answers with AI -------------------------------------------------


# --- a local AI: Opengrader connects to it, never starts it -----------------


def _local(monkeypatch, *, answering: bool):  # noqa: ANN001, ANN202
    from types import SimpleNamespace

    resolved = SimpleNamespace(
        kind="local", host="http://127.0.0.1:11434", text_model="grader:1", timeout_seconds=120.0
    )
    checked: list[float] = []

    def ensure_ready(current, *, purpose):  # noqa: ANN001, ANN202
        checked.append(current.timeout_seconds)
        if not answering:
            raise RuntimeError("Could not reach Ollama at http://127.0.0.1:11434")

    monkeypatch.setattr(answer_fill_screen.app_config, "resolve", lambda: resolved)
    monkeypatch.setattr(
        answer_fill_screen.app_config,
        "with_overrides",
        lambda current, **changes: SimpleNamespace(**{**vars(current), **changes}),
    )
    monkeypatch.setattr(answer_fill_screen.app_config, "ensure_ready", ensure_ready)
    monkeypatch.setattr(answer_fill_screen.app_config, "text_generate", lambda *_a, **_k: "the model")
    return resolved, checked


def test_the_ai_button_is_offered_only_for_a_local_ai_that_is_answering(monkeypatch) -> None:  # noqa: ANN001
    _local(monkeypatch, answering=True)
    assert answer_fill_screen.ai_suggest_ready() is True

    _resolved, checked = _local(monkeypatch, answering=False)
    assert answer_fill_screen.ai_suggest_ready() is False
    # A quick check: a server that is not there is not waited on for a whole request.
    assert checked and checked[0] <= 5


def test_asking_a_local_ai_that_is_not_running_says_so_and_starts_nothing(monkeypatch) -> None:  # noqa: ANN001
    resolved, _checked = _local(monkeypatch, answering=True)
    assert answer_fill_screen.ai_generate(resolved, questions=3) == "the model"

    resolved, _checked = _local(monkeypatch, answering=False)
    with pytest.raises(RuntimeError, match="Could not reach"):
        answer_fill_screen.ai_generate(resolved, questions=3)
