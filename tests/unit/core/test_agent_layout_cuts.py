"""The `cuts` layout job: an assistant places answers on papers cut by guessing."""

from __future__ import annotations

import io
import json
from pathlib import Path

import pytest

from opengrader.core.agent import AgentError, prepare_layout_folder, review_layout, use_layout
from opengrader.core.agent import layout_cuts
from opengrader.core.agent.layout import (
    check_proposal,
    layout_image,
    layout_images,
    layout_preview,
    read_layout,
    read_proposal,
    teacher_record,
)
from opengrader.core.agent.layout_cuts import set_cut
from opengrader.core.agent.mcp import McpServer
from opengrader.core.agent.page_redaction import PageRedaction
from opengrader.core.pages.freeform import FREEFORM_WARNING, Segment, read_regions, write_regions
from opengrader.core.pages.regions import RegionError, question_cuts, set_question_cut
from opengrader.core.source_location import QuestionSourceSegment
from opengrader.core.submissions.student_file import (
    StudentSubmissionDocument,
    StudentSubmissionQuestion,
    load_student_submission_markdown,
    render_student_submission_markdown,
)

QA = """---
title: Quiz 1
---

- (5 points) Explain what a loop does.
  - **Correct**
    - repeats code
  - **Rubric**
    - Correct (+0)
    - Partially Correct (-2)
    - Incorrect (-5)
- (5 points) Name one sorting algorithm.
  - **Correct**
    - merge sort
  - **Rubric**
    - Correct (+0)
    - Partially Correct (-2)
    - Incorrect (-5)
- (5 points) What is a stack?
  - **Correct**
    - last in first out
  - **Rubric**
    - Correct (+0)
    - Partially Correct (-2)
    - Incorrect (-5)
"""

STUDENTS = {"smith_1": ("John Smith", "900000001"), "jones_2": ("Alice Jones", "800000002")}


def _scan_pdf(path: Path, name: str, student_id: str) -> None:
    """Two image-only pages: a name header on page 1, plain answers on page 2."""
    import fitz
    from PIL import Image, ImageDraw, ImageFont

    path.parent.mkdir(parents=True, exist_ok=True)
    doc = fitz.open()
    for number in (1, 2):
        image = Image.new("RGB", (1275, 1650), "white")
        pen = ImageDraw.Draw(image)
        font = ImageFont.load_default(size=70)
        if number == 1:
            pen.text((100, 100), f"Name: {name}", fill="black", font=font)
            pen.text((100, 220), f"ID: {student_id}", fill="black", font=font)
        for line in range(4):
            pen.text((100, 500 + 250 * line), f"{line + 1}) some answer words here", fill="black", font=font)
        buffer = io.BytesIO()
        image.save(buffer, format="PNG")
        doc.new_page(width=612, height=792).insert_image(fitz.Rect(0, 0, 612, 792), stream=buffer.getvalue())
    doc.save(str(path))
    doc.close()


def _paper(klass: Path, stem: str) -> Path:
    name, student_id = STUDENTS[stem]
    folder = klass / "submissions" / stem
    folder.mkdir(parents=True)
    _scan_pdf(klass / "student-pdfs" / f"{stem}.pdf", name, student_id)
    (folder / "responses").mkdir()
    segments = {
        "q1": ((1, (0.0, 0.1, 1.0, 0.5)),),
        "q2": ((1, (0.0, 0.0, 1.0, 1.0)), (2, (0.0, 0.0, 1.0, 1.0))),  # a guess: whole pages
        "q3": ((2, (0.0, 0.5, 1.0, 1.0)),),
    }
    document = StudentSubmissionDocument(
        student_name=name,
        student_id=student_id,
        course_code=None,
        assignment_title="",
        assignment_version=None,
        source_pdf=f"../../student-pdfs/{stem}.pdf",
        questions=[
            StudentSubmissionQuestion(
                question_id=qid,
                prompt="",
                possible_points=5.0,
                response_image_path=f"responses/{qid}.png",
                response_text=f"old reading {qid}",
                points_awarded=4.0 if qid == "q2" else None,
                source_segments=tuple(
                    QuestionSourceSegment(page, (b[0], b[1], b[2] - b[0], b[3] - b[1])) for page, b in parts
                ),
            )
            for qid, parts in segments.items()
        ],
        scan_warnings=(f"{FREEFORM_WARNING} q2 not found",),
    )
    md = folder / f"{stem}.submission.md"
    md.write_text(render_student_submission_markdown(document), encoding="utf-8")
    write_regions(
        folder,
        {
            "version": 1,
            "page_count": 2,
            "questions": {
                qid: {
                    "segments": [{"page": p, "box": list(b)} for p, b in parts],
                    "found": qid != "q2",
                    "by": "numbers" if qid != "q2" else "guess",
                    "marker": "",
                }
                for qid, parts in segments.items()
            },
            "markers": [],
        },
    )
    return md


@pytest.fixture()
def klass(tmp_path: Path) -> Path:
    folder = tmp_path / "quiz1"
    folder.mkdir()
    (folder / "qa.md").write_text(QA, encoding="utf-8")
    _paper(folder, "smith_1")
    _paper(folder, "jones_2")
    return folder


@pytest.fixture()
def no_ocr(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, int]]:
    """Redaction without Tesseract: every page passes (the real thing has its own tests).
    The returned list names pages to withhold, as (alias, page)."""
    withheld: list[tuple[str, int]] = []

    def fake(items, *, max_side=None, **_kw):  # noqa: ANN001, ANN003
        out = {}
        for key, image, _identities in items:
            if key in withheld:
                out[key] = PageRedaction(None, 0, "a name could still be read")
            else:
                shrunk = image.copy()
                shrunk.thumbnail((max_side or 1600,) * 2)
                out[key] = PageRedaction(shrunk, 0)
        return out

    monkeypatch.setattr(layout_cuts, "redact_pages", fake)
    monkeypatch.setattr(layout_cuts, "require_tesseract", lambda: None)
    return withheld


def _prepare(klass: Path, **options):  # noqa: ANN202
    return prepare_layout_folder("cuts", klass, run_as="og-test", **options)


def _alias_of(klass: Path, folder_id: str, stem: str) -> str:
    papers = teacher_record(klass, folder_id)["papers"]
    return next(alias for alias, info in papers.items() if Path(info["submission"]).parent.name == stem)


# -- prepare ----------------------------------------------------------------------


def test_prepare_gives_aliases_pages_and_questions_and_no_identity(klass: Path, no_ocr) -> None:
    made = _prepare(klass)
    layout = read_layout(made.path)
    assert made.path == klass.parent / "quiz1-ai-cuts"
    assert sorted(p["alias"] for p in layout["papers"]) == ["P01", "P02"]
    paper = layout["papers"][0]
    assert paper["page_count"] == 2 and all(p["file"].startswith("pages/P0") for p in paper["pages"])
    q2 = next(q for q in paper["questions"] if q["id"] == "q2")
    assert q2["to_place"] and q2["points"] == 5 and "sorting" in q2["prompt"]
    assert q2["cut"]["by"] == "guess" and q2["cut"]["found"] is False
    q1 = next(q for q in paper["questions"] if q["id"] == "q1")
    assert not q1["to_place"] and q1["cut"]["by"] == "numbers"
    assert (made.path / "pages" / "P01-p2.png").is_file()
    assert "checked" in layout["redaction"].lower() or "no roster" in layout["redaction"].lower()

    # Nothing from the papers anywhere in the folder: names, IDs, file names.
    secrets = ["John", "Smith", "Alice", "Jones", "900000001", "800000002", "smith_1", "jones_2", "old reading", "Response text"]
    for path in made.path.rglob("*"):
        assert not any(s in path.name for s in secrets), path
        if path.is_file() and path.suffix in {".json", ".md"}:
            text = path.read_text(encoding="utf-8")
            assert not any(s in text for s in secrets), path

    record = teacher_record(klass, made.folder_id)
    assert {Path(i["submission"]).parent.name for i in record["papers"].values()} == {"smith_1", "jones_2"}
    assert all(isinstance(i["mtime_ns"], int) for i in record["papers"].values())
    assert "AGENTS.md" in {p.name for p in made.path.iterdir()}
    assert "layout_cut" not in (made.path / "AGENTS.md").read_text() and "og agent layout cut" in (made.path / "AGENTS.md").read_text()


def test_a_page_showing_the_name_in_large_clear_text_is_painted_or_withheld(klass: Path) -> None:
    from opengrader.core.agent.page_redaction import require_tesseract

    try:
        require_tesseract()
    except AgentError:
        pytest.skip("Tesseract is not installed")
    made = _prepare(klass, paper="smith_1")
    layout = read_layout(made.path)
    page1 = layout["papers"][0]["pages"][0]
    if page1.get("withheld"):
        assert page1["reason"] and not (made.path / "pages" / "P01-p1.png").exists()
        return
    import pytesseract
    from PIL import Image

    text = pytesseract.image_to_string(Image.open(made.path / page1["file"]), config="--psm 6").casefold()
    assert "smith" not in text and "900000001" not in text


def test_a_withheld_page_is_listed_not_written_and_all_withheld_drops_the_paper(klass: Path, no_ocr) -> None:
    no_ocr.append(("P01", 1))
    no_ocr.append(("P02", 1))
    no_ocr.append(("P02", 2))
    made = _prepare(klass)
    layout = read_layout(made.path)
    kept = {p["alias"]: p for p in layout["papers"]}
    # One paper is kept with one withheld page; the other lost every page and was dropped.
    assert len(kept) == 1 and layout["withheld_pages"] == 1
    page = kept[next(iter(kept))]["pages"][0]
    assert page["withheld"] and "reason" in page and "file" not in page
    assert not list(made.path.glob("pages/P01-p1.png"))
    assert any("Every page" in note for note in teacher_record(klass, made.folder_id)["teacher_notes"])


def test_every_page_withheld_everywhere_refuses_and_leaves_no_folder(klass: Path, no_ocr) -> None:
    no_ocr.extend((a, n) for a in ("P01", "P02") for n in (1, 2))
    with pytest.raises(AgentError, match="withheld"):
        _prepare(klass)
    assert not (klass.parent / "quiz1-ai-cuts").exists()


def test_nothing_guessed_is_refused_in_plain_words(klass: Path, no_ocr) -> None:
    for stem in STUDENTS:
        folder = klass / "submissions" / stem
        data = read_regions(folder)
        data["questions"]["q2"].update(found=True, by="numbers")
        write_regions(folder, data)
    with pytest.raises(AgentError, match="found from the numbers on the page"):
        _prepare(klass)


def test_filters_narrow_the_papers_and_questions(klass: Path, no_ocr) -> None:
    layout = read_layout(_prepare(klass, paper="jones_2").path)
    assert len(layout["papers"]) == 1
    with pytest.raises(AgentError, match="matching"):
        _prepare(klass, question="q1")
    with pytest.raises(AgentError, match="matching"):
        _prepare(klass, paper="nobody")


def test_a_missing_tesseract_refuses_with_no_override(klass: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def broken() -> None:
        raise AgentError("Tesseract is not working here")

    monkeypatch.setattr(layout_cuts, "require_tesseract", broken)
    with pytest.raises(AgentError, match="Tesseract"):
        _prepare(klass)
    assert not (klass.parent / "quiz1-ai-cuts").exists()


# -- the assistant's cut -----------------------------------------------------------


def test_cut_is_validated_and_saved(klass: Path, no_ocr) -> None:
    folder = _prepare(klass).path
    result = set_cut(folder, "P01", "q2", "2:0.40-0.85")
    assert result.errors == []
    assert read_proposal(folder)["papers"]["P01"]["q2"]["segments"] == [{"page": 2, "box": [0.0, 0.4, 1.0, 0.85]}]
    assert any("P02 q2 has no place" in w for w in result.warnings)
    set_cut(folder, "P01", "q2", "1:0.6-1,2:0-0.3")
    assert len(read_proposal(folder)["papers"]["P01"]["q2"]["segments"]) == 2
    set_cut(folder, "P01", "q2", clear=True)
    assert read_proposal(folder)["papers"]["P01"] == {}


@pytest.mark.parametrize(
    ("paper", "question", "pages", "message"),
    [
        ("P09", "q2", "1", "no paper"),
        ("P01", "q1", "1", "to place"),
        ("P01", "q9", "1", "to place"),
        ("P01", "q2", "5", "not one of this paper's pages"),
        ("P01", "q2", "2:0.5-0.505", "empty or upside down"),
        ("P01", "q2", "x", "could not read"),
        ("P01", "q2", "", "give --pages"),
    ],
)
def test_bad_cuts_are_refused_and_nothing_is_saved(klass: Path, no_ocr, paper, question, pages, message) -> None:
    folder = _prepare(klass).path
    before = read_proposal(folder)
    with pytest.raises(AgentError, match=message):
        set_cut(folder, paper, question, pages)
    assert read_proposal(folder) == before


def test_a_withheld_page_cannot_hold_a_place(klass: Path, no_ocr) -> None:
    no_ocr.append(("P01", 2))
    folder = _prepare(klass).path
    with pytest.raises(AgentError, match="withheld"):
        set_cut(folder, "P01", "q2", "2:0.4-0.8")
    set_cut(folder, "P01", "q2", "1:0.4-0.8")


def test_overlapping_places_and_unplaced_questions_are_warnings(klass: Path, no_ocr) -> None:
    folder = _prepare(klass).path
    # q3's current found cut is page 2, 50%-100%.
    result = set_cut(folder, "P01", "q2", "2:0.4-0.8")
    assert any("overlap" in w for w in result.warnings)
    clean = set_cut(folder, "P01", "q2", "2:0.1-0.5")
    assert not any("overlap" in w for w in clean.warnings)
    assert check_proposal(folder).ok


def test_preview_draws_each_paper_and_only_known_names_are_viewable(klass: Path, no_ocr) -> None:
    folder = _prepare(klass).path
    set_cut(folder, "P01", "q2", "2:0.1-0.4")
    written = layout_preview(folder)
    assert [p.name for p in written] == ["proposal-P01-p2.png"]
    assert layout_image(folder, "proposal-P01-p2.png").is_file()
    assert "proposal-P01-p2.png" in layout_images(folder)
    for bad in ("../layout.json", "proposal-P01-p2.png/../../layout.json", "proposal-P0x-p2.png", "proposal-P01-p9.png", "/etc/passwd"):
        with pytest.raises(AgentError):
            layout_image(folder, bad)


# -- use --------------------------------------------------------------------------


def _first(klass: Path, made) -> tuple[str, Path]:  # noqa: ANN001
    alias = _alias_of(klass, made.folder_id, "smith_1")
    return alias, klass / "submissions" / "smith_1" / "smith_1.submission.md"


def test_use_places_the_answer_by_the_assistant_keeps_the_grade_and_drops_the_warning(klass: Path, no_ocr) -> None:
    made = _prepare(klass)
    alias, md = _first(klass, made)
    set_cut(made.path, alias, "q2", "1:0.5-1")
    lines = review_layout(made.path).lines
    assert any("smith_1 q2" in line and "page 1" in line for line in lines)

    result = use_layout(made.path)
    assert "Placed 1 answer" in result.message and "reading again" in result.message
    document = load_student_submission_markdown(md)
    q2 = next(q for q in document.questions if q.question_id == "q2")
    assert q2.points_awarded == 4.0 and q2.response_text == ""
    assert [(s.page_number, round(s.bbox_norm[1], 2)) for s in q2.source_segments] == [(1, 0.5)]
    cut = {c.question_id: c for c in question_cuts(md)}["q2"]
    assert cut.by == "assistant" and cut.found
    assert read_regions(md.parent)["questions"]["q2"]["by"] == "assistant"
    assert not any(w.startswith(FREEFORM_WARNING) for w in document.scan_warnings)
    # The other paper had no proposal: it is untouched and still a guess.
    other = klass / "submissions" / "jones_2" / "jones_2.submission.md"
    assert any(w.startswith(FREEFORM_WARNING) for w in load_student_submission_markdown(other).scan_warnings)
    assert teacher_record(klass, made.folder_id)["applied_at"]


def test_a_paper_saved_since_is_skipped_and_never_overwritten(klass: Path, no_ocr) -> None:
    made = _prepare(klass)
    alias, md = _first(klass, made)
    other_alias = _alias_of(klass, made.folder_id, "jones_2")
    set_cut(made.path, alias, "q2", "1:0.5-1")
    set_cut(made.path, other_alias, "q2", "2:0.1-0.4")
    md.write_text(md.read_text(encoding="utf-8") + "\n", encoding="utf-8")  # someone saved it
    edited = md.read_text(encoding="utf-8")

    result = use_layout(made.path)
    assert "changed since the folder was made" in result.message
    assert md.read_text(encoding="utf-8") == edited
    assert {c.question_id: c for c in question_cuts(md)}["q2"].by == "guess"
    jones = klass / "submissions" / "jones_2" / "jones_2.submission.md"
    assert {c.question_id: c for c in question_cuts(jones)}["q2"].by == "assistant"


def test_two_answers_on_one_paper_both_apply(klass: Path, no_ocr) -> None:
    # Mark q3 as a guess too, so one paper has two to place; the second cut must
    # use the file's new save time, not the one recorded when the folder was made.
    folder = klass / "submissions" / "smith_1"
    data = read_regions(folder)
    data["questions"]["q3"].update(found=False, by="guess")
    write_regions(folder, data)
    made = _prepare(klass, paper="smith_1")
    alias, md = _first(klass, made)
    set_cut(made.path, alias, "q2", "1:0.5-1")
    set_cut(made.path, alias, "q3", "2:0.1-0.6")
    result = use_layout(made.path)
    assert "Placed 2 answer" in result.message and "Not placed" not in result.message
    assert {c.question_id: c.by for c in question_cuts(md)}["q3"] == "assistant"


def test_a_cut_the_teacher_made_by_hand_since_is_never_replaced(klass: Path, no_ocr) -> None:
    made = _prepare(klass)
    alias, md = _first(klass, made)
    set_cut(made.path, alias, "q2", "1:0.5-1")
    set_question_cut(md, "q2", [Segment(2, (0.0, 0.0, 1.0, 0.3))])  # by hand: also changes the file
    result = use_layout(made.path)
    assert "Placed 0 answer" in result.message and "Not placed" in result.message
    cut = {c.question_id: c for c in question_cuts(md)}["q2"]
    assert cut.by == "person" and cut.segments[0].page == 2


def test_use_with_an_empty_proposal_is_refused(klass: Path, no_ocr) -> None:
    made = _prepare(klass)
    assert review_layout(made.path).lines == ["The assistant has not placed any answer yet."]
    with pytest.raises(AgentError, match="not placed any answer"):
        use_layout(made.path)


def test_assistant_is_a_valid_author_and_unknown_ones_are_not(klass: Path) -> None:
    md = klass / "submissions" / "smith_1" / "smith_1.submission.md"
    with pytest.raises(RegionError, match="placed by"):
        set_question_cut(md, "q2", [Segment(1, (0.0, 0.0, 1.0, 0.5))], by="nobody")


# -- MCP and the command -------------------------------------------------------------


def test_mcp_offers_layout_cut_not_layout_region_and_it_works(klass: Path, no_ocr) -> None:
    folder = _prepare(klass).path
    server = McpServer(folder)

    def call(method: str, params: dict | None = None) -> dict:
        return server.handle({"jsonrpc": "2.0", "id": 1, "method": method, **({"params": params} if params else {})})  # type: ignore[return-value]

    names = {t["name"] for t in call("tools/list")["result"]["tools"]}
    assert "layout_cut" in names and "layout_region" not in names and "layout_split" not in names
    reply = call("tools/call", {"name": "layout_cut", "arguments": {"paper": "P01", "question": "q2", "pages": "2:0.1-0.4"}})
    assert not reply["result"].get("isError")
    assert read_proposal(folder)["papers"]["P01"]["q2"]["segments"][0]["page"] == 2
    assert layout_cuts.PURPOSE_SPEC.mcp_tool["name"] == "layout_cut"


def test_cut_command_saves_and_reports(klass: Path, no_ocr, monkeypatch: pytest.MonkeyPatch) -> None:
    from click.testing import CliRunner

    folder = _prepare(klass).path
    monkeypatch.chdir(folder)
    runner = CliRunner()
    command = layout_cuts._cut_command()
    ok = runner.invoke(command, ["--paper", "P01", "--question", "q2", "--pages", "2:0.1-0.4"])
    assert ok.exit_code == 0 and "saved" in ok.output
    bad = runner.invoke(command, ["--paper", "P01", "--question", "q2", "--pages", "7"])
    assert bad.exit_code == 2 and "not one of this paper's pages" in bad.output
    assert json.loads((folder / "proposal.json").read_text())["papers"]["P01"]["q2"]


# -- student writing is greyed out -----------------------------------------------------------------


def test_prepare_greys_out_the_writing_but_keeps_the_margin_numbers(klass: Path, no_ocr) -> None:
    """The fixture's pages are a name header and four lines '1) some answer
    words here' (no blank template): the name and the answers are greyed
    out, the '1)' ... '4)' in the left margin are kept."""
    import numpy as np
    from PIL import Image
    from unit.core.test_agent_writing_mask import is_grey

    made = _prepare(klass, paper="smith_1")
    layout = read_layout(made.path)
    assert "greyed out" in layout["redaction"] and "left margin" in layout["redaction"]
    for entry in layout["papers"][0]["pages"]:
        assert entry["writing_hidden"] is True
        with Image.open(made.path / entry["file"]) as picture:
            picture = picture.convert("RGB").resize((1275, 1650))
        grey = is_grey(picture, solid=False)
        dark = np.asarray(picture.convert("L")) < 100
        for line in range(4):
            top = 500 + 250 * line
            answer = (slice(top, top + 70), slice(260, 1100))
            number = (slice(top, top + 70), slice(95, 160))
            assert grey[answer].any() and not dark[answer].any()  # the answer is under grey: no ink shows
            assert dark[number].sum() > 50 and not is_grey(picture)[number].any()  # its number is kept
        if entry["page"] == 1:
            # The name and ID, wherever page_redaction would miss them: no ink shows.
            assert not dark[90:300, 330:1200].any()
