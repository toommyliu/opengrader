from __future__ import annotations

from pathlib import Path


from opengrader.tui.ui.screens.llm_eval_screen import (
    LlmEvalScreen,
)


def test_paths_are_relayed_verbatim_from_a_real_provider_shape(tmp_path: Path) -> None:
    screen = LlmEvalScreen(
        solutions_path=str(tmp_path / "qa.md"),
        submissions_path=str(tmp_path / "subs"),
    )
    assert screen._solutions_path.endswith("qa.md")
    assert screen._submissions_path.endswith("subs")
