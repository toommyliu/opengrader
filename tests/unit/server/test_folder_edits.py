"""A class folder open in the browser: rubric and student edits reach its files."""

from __future__ import annotations


from opengrader.core.grading.rubric_edit import diff_rubric_options
from opengrader.core.qa_file import QARubricFlatOption


# -- which option became which ------------------------------------------------


def _options(*pairs: tuple[str, float]) -> list[QARubricFlatOption]:
    return [QARubricFlatOption(label, points, "partial", "checklist") for label, points in pairs]


def test_an_option_edited_in_place_is_the_same_option_changed() -> None:
    diff = diff_rubric_options(
        _options(("Correct", 0), ("Sloppy", -2), ("Incorrect", -10)),
        _options(("Correct", 0), ("Untidy working", -3), ("Incorrect", -10)),
    )

    assert diff.renames == {"Sloppy": "Untidy working"}
    assert diff.deleted == ()


def test_a_removed_option_is_deleted_and_an_added_one_is_nobody_renamed() -> None:
    removed = diff_rubric_options(
        _options(("Correct", 0), ("Sloppy", -2), ("Incorrect", -10)),
        _options(("Correct", 0), ("Incorrect", -10)),
    )
    added = diff_rubric_options(
        _options(("Correct", 0), ("Incorrect", -10)),
        _options(("Correct", 0), ("Sloppy", -2), ("Incorrect", -10)),
    )

    assert [option.label for option in removed.deleted] == ["Sloppy"]
    assert removed.renames == {}
    assert added.deleted == () and added.renames == {}


def test_a_points_only_change_renames_nothing_but_is_a_change() -> None:
    diff = diff_rubric_options(
        _options(("Correct", 0), ("Sloppy", -2)), _options(("Correct", 0), ("Sloppy", -4))
    )

    assert diff.renames == {}
    assert [(old.points_delta, new.points_delta) for old, new in diff.changed] == [(-2, -4)]


# -- editing a rubric ---------------------------------------------------------


# -- the answer key edited in the folder --------------------------------------


# -- who a submission belongs to ----------------------------------------------


# -- answers ------------------------------------------------------------------


# -- grading again with the answer key ----------------------------------------
