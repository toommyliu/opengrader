from __future__ import annotations

from pathlib import Path


def test_the_course_file_is_found_by_walking_up_from_the_submissions(tmp_path: Path) -> None:
    from opengrader.tui.ui.screens.setup_screen import _find_course_file

    (tmp_path / "course.toml").write_text('name = "X"\n')
    deep = tmp_path / "exams" / "midterm" / "student-submissions"
    deep.mkdir(parents=True)
    assert _find_course_file(deep) == tmp_path / "course.toml"


def test_no_course_file_nearby_means_an_empty_field(tmp_path: Path) -> None:
    from opengrader.tui.ui.screens.setup_screen import _find_course_file

    deep = tmp_path / "a" / "b" / "subs"
    deep.mkdir(parents=True)
    assert _find_course_file(deep) is None
