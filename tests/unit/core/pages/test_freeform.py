from __future__ import annotations

from pathlib import Path

import fitz
import pytest

from opengrader.core.pages.freeform import (
    FREEFORM_WARNING,
    UNREAD,
    Marker,
    Word,
    best_layout,
    find_markers,
    fit_markers,
    layout_questions,
    margin_markers,
    merge_markers,
    numbered_items,
    parse_marker,
    read_regions,
    regions_payload,
    write_regions,
)
from opengrader.core.pages.outline import OutlineItem
from opengrader.core.pages.regions import (
    RegionError,
    parse_pages,
    question_cuts,
    set_question_cut,
)
from opengrader.core.pipeline import freeform_summary
from opengrader.core.submissions.student_file import (
    StudentSubmissionDocument,
    StudentSubmissionQuestion,
    load_student_submission_markdown,
    render_student_submission_markdown,
)


def _items(count: int) -> list[OutlineItem]:
    return [OutlineItem(f"q{n}", n, None, 5.0, f"Question {n}") for n in range(1, count + 1)]


def _line(page_words: list[Word], y: float, *texts: str, x: float = 0.08, line: int = 0) -> None:
    left = x
    for text in texts:
        width = 0.012 * max(1, len(text))
        page_words.append(Word(text, (left, y, left + width, y + 0.02), (1, 1, line)))
        left += width + 0.06 if left == x else width + 0.01


def _page(*lines: tuple[float, tuple[str, ...]], body_x: float = 0.16) -> list[Word]:
    words: list[Word] = []
    for index, (y, texts) in enumerate(lines):
        _line(words, y, *texts, line=index * 2)
        _line(words, y + 0.04, "more", "answer", "text", x=body_x, line=index * 2 + 1)
    return words


# ------------------------------------------------------------------ what counts as a number


@pytest.mark.parametrize(
    "first, second, expected",
    [
        ("1.", "", (1, None)),
        ("2)", "", (2, None)),
        ("(3)", "", (3, None)),
        ("Q4", "", (4, None)),
        ("Q", "5", (5, None)),
        ("#6", "", (6, None)),
        ("#", "7", (7, None)),
        ("Question", "8", (8, None)),
        ("Problem", "9:", (9, None)),
        ("3a)", "", (3, "a")),
        ("3(b)", "", (3, "b")),
        ("a)", "", (None, "a")),
        ("Ql", "", (1, None)),
    ],
)
def test_the_ways_students_number_answers_are_read(first, second, expected) -> None:
    parsed = parse_marker(first, second)
    assert parsed is not None and parsed[:2] == expected


@pytest.mark.parametrize("first, second", [("The", "CPU"), ("pi", "r"), ("No", "way"), ("pl", ""), ("I", "think")])
def test_ordinary_words_at_the_start_of_a_line_are_not_numbers(first, second) -> None:
    assert parse_marker(first, second) is None


def test_a_bare_number_counts_only_when_set_apart_from_its_line() -> None:
    assert parse_marker("7", "x", gap_after=0.1) is not None
    assert parse_marker("7", "x", gap_after=0.001) is None


def test_only_numbers_near_the_left_margin_are_markers() -> None:
    words = _page((0.1, ("1.", "The")), (0.3, ("2.", "Stack")))
    _line(words, 0.5, "3.", "indented", x=0.5, line=99)
    markers = find_markers([words])
    assert [m.number for m in markers] == [1, 2]


# ------------------------------------------------------------------ fitting the key


def _marker(page: int, y: float, number: int | None, part: str | None = None, strength: float = 1.0) -> Marker:
    return Marker(page, y, 0.08, number, part, f"{number}{part or ''}.", strength)


def test_numbers_inside_an_answer_do_not_steal_a_question() -> None:
    markers = [
        _marker(1, 0.1, 1),
        _marker(1, 0.3, 2),
        _marker(1, 0.35, 1, strength=0.9),  # a numbered list inside answer 2
        _marker(1, 0.4, 2, strength=0.9),
        _marker(1, 0.6, 3),
    ]
    anchors = fit_markers(markers, _items(3))
    assert [anchors[k].y for k in ("q1", "q2", "q3")] == [0.1, 0.3, 0.6]


def test_a_mark_whose_number_was_not_read_fills_only_a_gap() -> None:
    unread = Marker(1, 0.1, 0.08, UNREAD, None, "t)", 0.3)
    markers = [unread, _marker(1, 0.3, 2), _marker(1, 0.5, 3)]
    anchors = fit_markers(markers, _items(3))
    assert anchors["q1"] is unread
    # Where every number was read, an unread mark takes nothing.
    full = [_marker(1, 0.1, 1), Marker(1, 0.2, 0.08, UNREAD, None, "t)", 0.3), _marker(1, 0.3, 2), _marker(1, 0.5, 3)]
    assert fit_markers(full, _items(3))["q2"].y == 0.3


def test_parts_are_found_between_their_question_and_the_next() -> None:
    items = [
        OutlineItem("q1", 1, None, 5.0, ""),
        OutlineItem("q2", 2, None, 10.0, "", stem=True),
        OutlineItem("q2a", 2, "a", 5.0, ""),
        OutlineItem("q2b", 2, "b", 5.0, ""),
        OutlineItem("q3", 3, None, 5.0, ""),
    ]
    markers = [
        _marker(1, 0.1, 1),
        _marker(1, 0.15, None, "b"),  # a "b)" in answer 1 is not part 2b
        _marker(1, 0.3, 2),
        _marker(1, 0.32, None, "a"),
        _marker(1, 0.45, None, "b"),
        _marker(1, 0.7, 3),
    ]
    anchors = fit_markers(markers, items)
    assert anchors["q2a"].y == 0.32 and anchors["q2b"].y == 0.45
    assert "q2" not in anchors


def test_a_first_part_with_no_letter_starts_at_its_question_s_number() -> None:
    items = [OutlineItem("q1", 1, None, 5.0, "", stem=True), OutlineItem("q1a", 1, "a", 5.0, ""), OutlineItem("q1b", 1, "b", 5.0, "")]
    markers = [_marker(1, 0.1, 1), _marker(1, 0.4, None, "b")]
    anchors = fit_markers(markers, items)
    assert anchors["q1a"].y == 0.1 and anchors["q1b"].y == 0.4


# ------------------------------------------------------------------ cutting


def test_each_answer_runs_from_its_number_to_the_next_across_pages() -> None:
    markers = [_marker(1, 0.1, 1), _marker(1, 0.7, 2), _marker(2, 0.4, 3)]
    layout = layout_questions(markers, _items(3), page_count=2)
    q1, q2, q3 = layout.questions
    assert [s.page for s in q1.segments] == [1]
    assert q1.segments[0].box[3] == pytest.approx(0.7 - 0.012)
    assert [s.page for s in q2.segments] == [1, 2]
    assert q2.segments[1].box[3] == pytest.approx(0.4 - 0.012)
    assert [s.page for s in q3.segments] == [2] and q3.segments[0].box[3] == pytest.approx(0.99)
    assert layout.warnings == [] and layout.missing == []


def test_a_question_not_found_shows_where_it_must_be_and_is_named() -> None:
    markers = [_marker(1, 0.1, 1), _marker(2, 0.2, 3)]
    layout = layout_questions(markers, _items(3), page_count=2)
    q2 = layout.questions[1]
    assert not q2.found
    assert [s.page for s in q2.segments] == [1, 2]  # from question 1 down to question 3
    assert layout.warnings and layout.warnings[0].startswith(FREEFORM_WARNING)
    assert "question 2" in layout.warnings[0]


def test_with_no_numbers_at_all_every_question_shows_every_page() -> None:
    layout = layout_questions([], _items(2), page_count=3)
    assert all([s.page for s in q.segments] == [1, 2, 3] for q in layout.questions)
    assert "no question numbers" in layout.warnings[0]


def test_without_a_key_the_paper_s_own_numbers_are_the_questions() -> None:
    markers = [_marker(1, 0.1, 1), _marker(1, 0.3, 2), _marker(1, 0.32, 7), _marker(1, 0.5, 3)]
    assert [item.key for item in numbered_items(markers)] == ["q1", "q2", "q3"]


def test_the_key_version_the_numbers_fit_best_is_used() -> None:
    markers = [_marker(1, 0.1, 1), _marker(1, 0.4, 2)]
    layout, items = best_layout(markers, [_items(5), _items(2)], page_count=1)
    assert len(items) == 2 and layout.missing == []


def test_two_reads_of_one_mark_that_disagree_are_both_kept() -> None:
    merged = merge_markers([_marker(1, 0.3, 5)], [_marker(1, 0.305, 3), _marker(1, 0.31, 5)])
    assert sorted(m.number for m in merged) == [3, 5]


def test_margin_reads_map_a_lone_misread_mark_or_call_it_unread() -> None:
    words = [Word("é.", (0.08, 0.5, 0.1, 0.52), (-1, 0, 0)), Word("F.", (0.08, 0.7, 0.1, 0.72), (-1, 1, 0))]
    markers = margin_markers(1, words)
    assert [m.number for m in markers] == [6, UNREAD]


# ------------------------------------------------------------------ moving a cut by hand


def _paper(tmp_path: Path, pages: int = 2) -> Path:
    folder = tmp_path / "submissions" / "smithjohn_1001_501"
    folder.mkdir(parents=True)
    pdf = tmp_path / "student-pdfs" / "smithjohn_1001_501.pdf"
    pdf.parent.mkdir(parents=True)
    doc = fitz.open()
    for index in range(pages):
        doc.new_page(width=612, height=792).insert_text((72, 100), f"page {index + 1}")
    doc.save(pdf)
    doc.close()
    markers = [_marker(1, 0.1, 1), _marker(2, 0.5, 3)]
    layout = layout_questions(markers, _items(3), page_count=pages)
    document = StudentSubmissionDocument(
        student_name="John Smith",
        student_id="900000001",
        course_code=None,
        assignment_title="",
        assignment_version=None,
        source_pdf="../../student-pdfs/smithjohn_1001_501.pdf",
        questions=[
            StudentSubmissionQuestion(
                question_id=q.key,
                prompt="",
                possible_points=5.0,
                response_image_path=f"responses/{q.key}.png",
                response_text="old reading",
                points_awarded=4.0 if q.key == "q2" else None,
                source_segments=(),
            )
            for q in layout.questions
        ],
        scan_warnings=tuple(layout.warnings),
    )
    md = folder / "smithjohn_1001_501.submission.md"
    md.write_text(render_student_submission_markdown(document), encoding="utf-8")
    write_regions(folder, regions_payload(layout))
    return md


def test_placing_an_answer_by_hand_recuts_it_keeps_its_grade_and_clears_its_reading(tmp_path) -> None:
    md = _paper(tmp_path)
    set_question_cut(md, "q2", parse_pages("2:0.1-0.45"))

    document = load_student_submission_markdown(md)
    q2 = next(q for q in document.questions if q.question_id == "q2")
    assert q2.points_awarded == 4.0
    assert q2.response_text == ""
    assert [(s.page_number, round(s.bbox_norm[1], 2)) for s in q2.source_segments] == [(2, 0.1)]
    assert (md.parent / "responses" / "q2.png").exists()
    cuts = {cut.question_id: cut for cut in question_cuts(md)}
    assert cuts["q2"].by == "person" and cuts["q2"].found
    # Nothing is a guess any more, so the warning that said so is gone.
    assert not any(w.startswith(FREEFORM_WARNING) for w in document.scan_warnings)


def test_the_automatic_cut_before_a_placed_answer_now_ends_where_it_begins(tmp_path) -> None:
    md = _paper(tmp_path)
    set_question_cut(md, "q2", parse_pages("1:0.6-1"))
    q1 = {cut.question_id: cut for cut in question_cuts(md)}["q1"]
    assert [s.page for s in q1.segments] == [1]
    assert q1.segments[0].box[3] == pytest.approx(0.6)
    assert q1.by == "numbers"


def test_a_cut_on_a_page_the_paper_does_not_have_is_refused(tmp_path) -> None:
    md = _paper(tmp_path)
    with pytest.raises(RegionError, match="page 5"):
        set_question_cut(md, "q2", parse_pages("5"))
    with pytest.raises(RegionError, match="no question"):
        set_question_cut(md, "q9", parse_pages("1"))


@pytest.mark.parametrize("spec", ["", "x", "3-1", "1-2:0.1-0.4"])
def test_page_specs_that_make_no_sense_are_explained(spec) -> None:
    with pytest.raises(RegionError):
        parse_pages(spec)


def test_page_specs() -> None:
    assert [(s.page, s.box[1], s.box[3]) for s in parse_pages("2-3,4:0.25-0.5")] == [
        (2, 0.0, 1.0),
        (3, 0.0, 1.0),
        (4, 0.25, 0.5),
    ]


# ------------------------------------------------------------------ the run says so


def test_a_run_says_how_many_papers_were_handwritten_and_which_to_check(tmp_path) -> None:
    md = _paper(tmp_path)
    clause, detail = freeform_summary([md])
    assert "1 handwritten" in clause and "1 need a look" in clause
    assert "q2" in detail
    assert read_regions(md.parent)["questions"]["q2"]["by"] == "guess"
    assert freeform_summary([tmp_path / "printed" / "x.submission.md"]) is None
