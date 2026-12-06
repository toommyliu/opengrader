"""A class folder opened from classic: browser grades are written into its files."""

from __future__ import annotations

from pathlib import Path

import pytest

from opengrader.core.workspace.folder_session import (
    FOLDER_SESSION,
    load_folder_session,
    start_folder_session,
)
from opengrader.core.workspace import writeback
from integration.server.test_folder_session import quiz


# -- marker ------------------------------------------------------------------


def test_the_marker_round_trips_and_a_damaged_one_is_no_session(tmp_path: Path) -> None:
    assert load_folder_session(tmp_path) is None

    started = start_folder_session(tmp_path, "a1")
    again = start_folder_session(tmp_path, "a1")

    assert load_folder_session(tmp_path) == started == again
    assert not list((tmp_path / ".opengrader").glob("*.tmp"))
    for damaged in ("{not json", "[]", '{"version": 2, "assignment_id": "a1"}', '{"version": 1}'):
        (tmp_path / FOLDER_SESSION).write_text(damaged, encoding="utf-8")
        assert load_folder_session(tmp_path) is None


# -- write-through -----------------------------------------------------------


def test_a_file_changed_before_the_replace_is_not_overwritten(tmp_path: Path) -> None:
    path = tmp_path / "one.submission.md"
    path.write_text("old", encoding="utf-8")
    seen = writeback.file_fingerprint(path)
    path.write_text("classic saved this", encoding="utf-8")

    with pytest.raises(writeback.FileChanged):
        writeback._replace_atomically(path, "browser", seen)

    assert path.read_text(encoding="utf-8") == "classic saved this"
    assert [p.name for p in tmp_path.iterdir()] == ["one.submission.md"]


# -- sync --------------------------------------------------------------------


# -- info, convert, refusals -------------------------------------------------


# -- classic's notice --------------------------------------------------------


def test_classic_is_warned_only_about_a_shared_workspace(quiz) -> None:
    from opengrader.core.workspace.folder_session import (
        end_folder_session,
        shared_workspace_for,
    )

    submissions = quiz["root"] / "student-submissions"
    assert shared_workspace_for(submissions) == quiz["root"].resolve()
    start_folder_session(quiz["root"], quiz["aid"])
    assert shared_workspace_for(submissions) is None
    end_folder_session(quiz["root"])
    # A folder the workspace does not hold is none of its business.
    other = quiz["root"] / "split-submissions"
    assert shared_workspace_for(other) is None
