"""Moving where a question's answer is cut from, by hand.

The one way a person changes a crop, whatever they used to say where the
answer is: a page number typed in the terminal (`opengrader regions set
… --pages 2`), or a box drawn on the page in the browser. The crop is cut
again from the student's own PDF, the submission file is told where it now
comes from, and its old reading is cleared (it was a reading of the old
crop). A grade already given is kept: moving a crop changes what the grader
sees, never what the student scored.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

from opengrader.core.source_location import QuestionSourceSegment

from .freeform import (
    FREEFORM_WARNING,
    REGIONS_FILENAME,
    Segment,
    crop_segments,
    read_regions,
    write_regions,
)

CUT_DPI = 200
# Who may place a cut with `set_question_cut`.
PLACED_BY = ("person", "assistant")
# Smaller than this is a slip of the mouse, not an answer.
_MIN_SIZE = 0.01


class RegionError(ValueError):
    """A cut that cannot be made: no such question or page, or an empty box."""


@dataclass(frozen=True)
class CutResult:
    mtime_ns: int
    # The questions whose crop changed: the one placed, and the one before it
    # when its automatic cut was shortened to end there.
    questions: tuple[str, ...]


@dataclass(frozen=True)
class QuestionCut:
    question_id: str
    segments: tuple[Segment, ...]
    found: bool  # False: placed by a guess the reader made and nobody checked
    # "numbers", "guess", "person" (placed by hand), "assistant" (placed by the
    # teacher's AI assistant and accepted by them; counts as checked, like
    # "person"), or "" for a printed assignment's own crop
    by: str


def _source_pdf(submission_md: Path, source_pdf: str) -> Path:
    path = Path(source_pdf)
    return path if path.is_absolute() else (submission_md.parent / path).resolve()


def page_count(submission_md: Path) -> int:
    import fitz

    from opengrader.core.submissions.student_file import load_student_submission_markdown

    document = load_student_submission_markdown(submission_md)
    with fitz.open(str(_source_pdf(submission_md, document.source_pdf))) as pdf:
        return pdf.page_count


def question_cuts(submission_md: str | Path) -> list[QuestionCut]:
    """Where each question's crop comes from now, in the file's order."""
    from opengrader.core.submissions.student_file import load_student_submission_markdown

    submission_md = Path(submission_md)
    document = load_student_submission_markdown(submission_md)
    saved = (read_regions(submission_md.parent) or {}).get("questions", {})
    cuts: list[QuestionCut] = []
    for question in document.questions:
        segments = tuple(
            Segment(
                segment.page_number,
                (
                    segment.bbox_norm[0],
                    segment.bbox_norm[1],
                    segment.bbox_norm[0] + segment.bbox_norm[2],
                    segment.bbox_norm[1] + segment.bbox_norm[3],
                ),
            )
            for segment in question.source_segments
        )
        record = saved.get(question.question_id, {})
        cuts.append(
            QuestionCut(
                question.question_id,
                segments,
                found=bool(record.get("found", True)),
                by=str(record.get("by", "")),
            )
        )
    return cuts


def _check(segments: Sequence[Segment], pages: int) -> tuple[Segment, ...]:
    if not segments:
        raise RegionError("say where the answer is: at least one page or box")
    checked: list[Segment] = []
    for segment in segments:
        if not 1 <= segment.page <= pages:
            raise RegionError(f"page {segment.page} is not in this paper (it has {pages})")
        x0, y0, x1, y1 = (min(1.0, max(0.0, value)) for value in segment.box)
        if x1 - x0 < _MIN_SIZE or y1 - y0 < _MIN_SIZE:
            raise RegionError(f"the box on page {segment.page} is too small to hold an answer")
        checked.append(Segment(segment.page, (x0, y0, x1, y1)))
    return tuple(checked)


def set_question_cut(
    submission_md: str | Path,
    question_id: str,
    segments: Sequence[Segment],
    *,
    expected_mtime_ns: int | None = None,
    by: str = "person",
) -> CutResult:
    """Cut `question_id`'s answer from `segments` of the student's PDF and
    say so in the submission file.

    `by` says who placed it: "person" (the default, every hand fix) or
    "assistant" (the teacher accepted their AI assistant's proposal,
    `core/agent/layout_cuts.py`). Both count as checked: the cut is no longer
    a guess, so nothing asks for another look.

    `expected_mtime_ns` refuses the change when someone saved the file since
    it was read (the same guard as a grade)."""
    from opengrader.core.concurrency import check_unmodified
    from opengrader.core.submissions.student_file import (
        load_student_submission_markdown,
        set_submission_frontmatter_markdown,
    )

    if by not in PLACED_BY:
        raise RegionError(f"a cut is placed by one of {', '.join(PLACED_BY)}, not {by!r}")

    from .freeform import render_pages

    submission_md = Path(submission_md)
    check_unmodified(submission_md, expected_mtime_ns)
    document = load_student_submission_markdown(submission_md)
    if not any(question.question_id == question_id for question in document.questions):
        raise RegionError(f"this paper has no question {question_id}")
    pdf = _source_pdf(submission_md, document.source_pdf)
    images = render_pages(pdf, CUT_DPI)
    segments = _check(segments, len(images))
    regions = read_regions(submission_md.parent) or {"version": 1, "page_count": len(images), "questions": {}}
    content = submission_md.read_text(encoding="utf-8")
    content = _write_cut(submission_md, content, regions, images, question_id, segments, by=by)
    changed = [question_id]

    # The automatic cut just before it ran on to the next number that was
    # found; it now ends where the answer a person placed begins.
    order = [question.question_id for question in document.questions]
    index = order.index(question_id)
    if index > 0:
        before = order[index - 1]
        record = regions["questions"].get(before, {})
        if record.get("by") in ("numbers", "guess"):
            trimmed = _ending_before(_segments_of(record), segments[0])
            if trimmed and trimmed != _segments_of(record):
                content = _write_cut(
                    submission_md, content, regions, images, before, trimmed,
                    by=record["by"], found=bool(record.get("found")),
                )
                changed.append(before)
    write_regions(submission_md.parent, regions)

    # Once nothing is a guess any more, the warning that said so is done.
    still_guessed = [key for key, item in regions["questions"].items() if not item.get("found")]
    if not still_guessed and any(w.startswith(FREEFORM_WARNING) for w in document.scan_warnings):
        content = set_submission_frontmatter_markdown(
            content,
            scan_warnings=tuple(w for w in document.scan_warnings if not w.startswith(FREEFORM_WARNING)),
        )
    submission_md.write_text(content, encoding="utf-8")
    return CutResult(submission_md.stat().st_mtime_ns, tuple(changed))


def _segments_of(record: dict) -> tuple[Segment, ...]:
    return tuple(Segment(int(item["page"]), tuple(item["box"])) for item in record.get("segments", []))


def _ending_before(segments: Sequence[Segment], start: Segment) -> tuple[Segment, ...]:
    """`segments` cut off where `start` begins (its page, its top)."""
    limit = (start.page, start.box[1])
    kept: list[Segment] = []
    for segment in segments:
        x0, y0, x1, y1 = segment.box
        if (segment.page, y0) >= limit:
            continue
        if segment.page == start.page and y1 > start.box[1]:
            y1 = start.box[1]
        if y1 - y0 >= _MIN_SIZE:
            kept.append(Segment(segment.page, (x0, y0, x1, y1)))
    return tuple(kept)


def _write_cut(
    submission_md: Path,
    content: str,
    regions: dict,
    images: list,
    question_id: str,
    segments: Sequence[Segment],
    *,
    by: str,
    found: bool = True,
) -> str:
    """Save the crop, and return `content` saying where it comes from now
    (its old reading cleared); `regions` records it."""
    from opengrader.core.submissions.student_file import (
        StudentSubmissionGradeUpdate,
        update_student_submission_markdown,
    )

    responses = submission_md.parent / "responses"
    responses.mkdir(parents=True, exist_ok=True)
    image_name = f"{question_id}.png"
    crop_segments(images, segments).save(responses / image_name)
    regions["questions"][question_id] = {
        "segments": [{"page": s.page, "box": list(s.box)} for s in segments],
        "found": found,
        "by": by,
        "marker": regions["questions"].get(question_id, {}).get("marker", ""),
    }
    return update_student_submission_markdown(
        content,
        StudentSubmissionGradeUpdate(
            question_id=question_id,
            response_image_path=f"{responses.name}/{image_name}",
            source_segments=tuple(
                QuestionSourceSegment(page_number=s.page, bbox_norm=s.bbox_norm) for s in segments
            ),
            response_text="",
            clear_response_confidence=True,
            clear_response_source=True,
        ),
    )


_PAGE_SPEC = re.compile(r"^(?P<first>\d+)(?:-(?P<last>\d+))?(?::(?P<top>[0-9.]+)-(?P<bottom>[0-9.]+))?$")


def parse_pages(spec: str) -> tuple[Segment, ...]:
    """`2` (page 2), `2-3` (pages 2 and 3), `2:0.4-0.8` (page 2 from 40% to
    80% of the way down), and several of them separated by commas."""
    segments: list[Segment] = []
    for part in (item.strip() for item in spec.split(",")):
        match = _PAGE_SPEC.match(part)
        if match is None:
            raise RegionError(
                f"could not read {part!r}: write a page (2), pages (2-3), or part of a page (2:0.4-0.8)"
            )
        first = int(match["first"])
        last = int(match["last"] or first)
        if last < first:
            raise RegionError(f"{part!r} runs backwards")
        top = float(match["top"]) if match["top"] else 0.0
        bottom = float(match["bottom"]) if match["bottom"] else 1.0
        if match["top"] and first != last:
            raise RegionError(f"{part!r}: part of a page is for one page at a time")
        for page in range(first, last + 1):
            segments.append(Segment(page, (0.0, top, 1.0, bottom)))
    return tuple(segments)


__all__ = [
    "CUT_DPI",
    "CutResult",
    "PLACED_BY",
    "QuestionCut",
    "REGIONS_FILENAME",
    "RegionError",
    "page_count",
    "parse_pages",
    "question_cuts",
    "set_question_cut",
]
