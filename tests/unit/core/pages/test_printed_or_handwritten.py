"""Which papers are read as a printed assignment, and which as pages a
student wrote from scratch (`pages/freeform.py`)."""

from __future__ import annotations

from pathlib import Path

from opengrader.core.pages.catalog import PageGroup, ScanPage
from opengrader.core.pages.extract import is_opengrader_page, is_printed_page
from opengrader.core.pages.layout import PageLayout, QuestionLabel
from opengrader.core.pages.outline import OutlineItem
from opengrader.core.submissions.processor import _crops_cover_the_key, _list_unfound_questions
from opengrader.core.submissions.student_file import StudentSubmissionQuestion


def _group(*, points: float | None, guided: bool = False, copies: int = 1) -> PageGroup:
    labels = (QuestionLabel("q1", 1, None, points, (0.05, 0.1, 0.1, 0.12)),)
    return PageGroup(
        id="g01",
        reference=ScanPage(Path("x.pdf"), 0),
        reference_turns=0,
        layout=PageLayout(labels=labels, guided=guided),
        copies_read=copies,
    )


def test_opengrader_s_own_point_labels_make_a_printed_page() -> None:
    assert is_opengrader_page(_group(points=10.0))
    assert is_printed_page(_group(points=10.0))


def test_labels_the_answer_key_found_carry_its_points_but_are_not_opengrader_s_print() -> None:
    guided = _group(points=10.0, guided=True)
    assert not is_opengrader_page(guided)
    assert not is_printed_page(guided)


def test_labels_confirmed_on_other_students_copies_are_a_printed_page() -> None:
    assert is_printed_page(_group(points=None, guided=True, copies=3))
    assert not is_printed_page(_group(points=None, copies=1))


def _question(key: str, cropped: bool = True) -> StudentSubmissionQuestion:
    return StudentSubmissionQuestion(
        question_id=key,
        prompt="",
        possible_points=5.0,
        response_image_path=f"responses/{key}.png" if cropped else None,
        response_text="",
    )


OUTLINE = (
    OutlineItem("q1", 1, None, 5.0, ""),
    OutlineItem("q2", 2, None, 10.0, "", stem=True),
    OutlineItem("q2a", 2, "a", 5.0, ""),
    OutlineItem("q2b", 2, "b", 5.0, ""),
)


def test_crops_cover_the_key_only_when_every_graded_question_has_one() -> None:
    assert _crops_cover_the_key([_question("q1"), _question("q2a"), _question("q2b")], (OUTLINE,))
    assert not _crops_cover_the_key([_question("q1"), _question("q2a")], (OUTLINE,))
    assert not _crops_cover_the_key([_question("q1"), _question("q2a"), _question("q2b", False)], (OUTLINE,))
    assert not _crops_cover_the_key([_question("q1")], ())


def test_a_question_no_page_showed_is_listed_crop_less_never_dropped() -> None:
    listed = _list_unfound_questions([_question("q1")], (OUTLINE,))
    assert [q.question_id for q in listed] == ["q1", "q2a", "q2b"]
    assert listed[1].response_image_path is None and listed[1].possible_points == 5.0
    # With versions, which questions this paper should have is not known.
    assert len(_list_unfound_questions([_question("q1")], (OUTLINE, OUTLINE))) == 1
