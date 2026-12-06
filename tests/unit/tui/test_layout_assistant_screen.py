"""The layout assistant dialog (answer areas, where papers start, guessed
answers) and the places that open it. The core work is stubbed: these tests
are about what the dialog shows, the two-press confirms and the entry points."""

from __future__ import annotations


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
