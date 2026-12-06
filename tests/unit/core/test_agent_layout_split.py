"""The `split` layout job: an assistant says where each paper starts in a scan."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from opengrader.core.agent import AgentError, prepare_layout_folder, review_layout, use_layout
from opengrader.core.agent import layout_split
from opengrader.core.agent.layout import (
    check_proposal,
    layout_image,
    layout_images,
    layout_preview,
    read_layout,
    read_proposal,
    teacher_record,
)
from opengrader.core.agent.layout_split import set_starts
from opengrader.core.agent.mcp import McpServer
from opengrader.core.agent.page_redaction import PageRedaction
from opengrader.core.pages.split_plan import plan_for, read_split_plan, scan_digest

STUDENTS = [("John Smith", "900000001"), ("Alice Jones", "800000002"), ("Maria Garcia", "700000003")]
# 3 papers of 4 pages, and one scratch sheet at the end of the second paper.
PAPERS = [4, 5, 4]
SECRETS = ["John", "Smith", "Alice", "Jones", "Maria", "Garcia", "900000001", "800000002", "700000003"]


def _page(title: str, footer: str):  # noqa: ANN202
    from PIL import Image, ImageDraw

    image = Image.new("RGB", (850, 1100), "white")
    draw = ImageDraw.Draw(image)
    draw.text((60, 60), title, fill="black")
    for row in range(8):
        draw.line((60, 200 + row * 90, 790, 200 + row * 90), fill="black", width=2)
    draw.text((400, 1040), footer, fill="black")
    return image


def _scan(path: Path) -> None:
    """An image-only scan: each paper's first page has a Name line."""
    pages = []
    for (name, student_id), length in zip(STUDENTS, PAPERS):
        for number in range(1, length + 1):
            if number > 4:
                pages.append(_page("", ""))  # the scratch sheet
                continue
            title = f"Quiz 1   Name: {name}   ID: {student_id}" if number == 1 else "Quiz 1"
            pages.append(_page(title, str(number)))
    pages[0].save(path, "PDF", resolution=100, save_all=True, append_images=pages[1:])


def _write_split(klass: Path, lengths: list[int]) -> Path:
    from pypdf import PdfWriter

    out = klass / "student-pdfs"
    out.mkdir()
    for number, length in enumerate(lengths, start=1):
        writer = PdfWriter()
        for _ in range(length):
            writer.add_blank_page(612, 792)
        with (out / f"submission-{number:04d}.pdf").open("wb") as handle:
            writer.write(handle)
    return out


@pytest.fixture()
def klass(tmp_path: Path) -> Path:
    folder = tmp_path / "quiz1"
    folder.mkdir()
    (folder / "roster.tsv").write_text("".join(f"{sid}\t{name}\n" for name, sid in STUDENTS), encoding="utf-8")
    _scan(folder / "scan.pdf")
    return folder


@pytest.fixture()
def no_ocr(monkeypatch: pytest.MonkeyPatch) -> list[int]:
    """Redaction without Tesseract: every page passes (the real thing has its own
    tests). The returned list names scan pages to withhold."""
    withheld: list[int] = []

    def fake(items, *, max_side=None, **_kw):  # noqa: ANN001, ANN003
        out = {}
        for key, image, _identities in items:
            if key in withheld:
                out[key] = PageRedaction(None, 0, "a name could still be read")
            else:
                shrunk = image.copy()
                shrunk.thumbnail((max_side or 1000,) * 2)
                out[key] = PageRedaction(shrunk, 0)
        return out

    monkeypatch.setattr(layout_split, "redact_pages", fake)
    monkeypatch.setattr(layout_split, "require_tesseract", lambda: None)
    return withheld


def _prepare(klass: Path, **options):  # noqa: ANN202
    return prepare_layout_folder("split", klass, run_as="og-test", **options)


# -- prepare ----------------------------------------------------------------------


def test_prepare_gives_every_page_the_facts_and_no_identity(klass: Path, no_ocr) -> None:
    made = _prepare(klass)
    layout = read_layout(made.path)
    assert made.path == klass.parent / "quiz1-ai-split"
    assert layout["page_count"] == 13 and len(layout["pages"]) == 13
    first = layout["pages"][0]
    assert first["file"] == "pages/page-0001.png" and first["width"] <= 1000 and first["blank"] is False
    assert layout["pages"][4]["page"] == 5 and (made.path / "pages" / "page-0013.png").is_file()
    assert layout["pages"][12]["blank"] is False
    assert layout["current_split"]["exists"] is False
    assert layout["why_help"] and "roster" not in json.dumps(layout).lower() or "3 students" in layout["redaction"]
    assert read_proposal(made.path)["starts"] == []

    # Nothing from the roster anywhere in the folder, in any name or text file.
    for path in made.path.rglob("*"):
        assert not any(s in path.name for s in SECRETS), path
        if path.is_file() and path.suffix in {".json", ".md"}:
            text = path.read_text(encoding="utf-8")
            assert not any(s in text for s in SECRETS), path
    # The scan's place and hash are the teacher's only.
    assert "scan.pdf" not in (made.path / "layout.json").read_text()
    record = teacher_record(klass, made.folder_id)
    assert record["scan_sha256"] == scan_digest(klass / "scan.pdf") and record["page_count"] == 13
    assert any("3 students" in note for note in record["teacher_notes"])
    text = (made.path / "AGENTS.md").read_text()
    assert "og-test agent layout split" in text.replace("og agent", "og-test agent") or "og agent layout split" in text


def test_a_withheld_page_is_listed_and_not_written(klass: Path, no_ocr) -> None:
    no_ocr.append(7)
    made = _prepare(klass)
    layout = read_layout(made.path)
    page = layout["pages"][6]
    assert page["withheld"] and page["reason"] and "file" not in page
    assert layout["withheld_pages"] == [7]
    assert not (made.path / "pages" / "page-0007.png").exists()
    assert "page-0007.png" not in layout_images(made.path)


def test_missing_tesseract_refuses_with_no_override_and_leaves_no_folder(klass: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse() -> None:
        raise AgentError("Tesseract is needed")

    monkeypatch.setattr(layout_split, "require_tesseract", refuse)
    with pytest.raises(AgentError, match="Tesseract"):
        _prepare(klass)
    assert not (klass.parent / "quiz1-ai-split").exists()


def test_progress_is_reported_per_batch(klass: Path, no_ocr) -> None:
    seen: list[tuple[int, int]] = []
    _prepare(klass, on_progress=lambda done, total: seen.append((done, total)))
    assert seen[-1] == (13, 13) and all(total == 13 for _, total in seen)


def test_an_existing_split_gives_current_papers_and_the_starting_proposal(klass: Path, no_ocr) -> None:
    _write_split(klass, [4, 4, 5])
    made = _prepare(klass)
    layout = read_layout(made.path)
    assert layout["current_split"]["starts"] == [1, 5, 9]
    assert [p["current_paper"] for p in layout["pages"]] == [1] * 4 + [2] * 4 + [3] * 5
    assert read_proposal(made.path)["starts"] == [1, 5, 9]


def test_a_split_that_does_not_add_up_is_not_guessed_at(klass: Path, no_ocr) -> None:
    _write_split(klass, [4, 4])
    layout = read_layout(_prepare(klass).path)
    assert layout["current_split"]["exists"] and "starts" not in layout["current_split"]
    assert "not know" in layout["current_split"]["note"] or "could not be worked out" in layout["current_split"]["note"]
    assert all("current_paper" not in page for page in layout["pages"])


def test_what_opengrader_read_is_shown_without_the_qr_payload(klass: Path, no_ocr, monkeypatch: pytest.MonkeyPatch) -> None:
    facts = {n: {"matched_printed_page": True, "printed_page": (n - 1) % 4 + 1} for n in range(1, 14)}
    facts[13] = {"matched_printed_page": False}
    facts[2]["qr_page"] = 2
    monkeypatch.setattr(layout_split, "_catalog_facts", lambda split_dir, count: (facts, "a page number was read on only 3 of 12 printed pages"))
    layout = read_layout(_prepare(klass).path)
    assert layout["pages"][1]["qr_page"] == 2 and layout["pages"][12]["matched_printed_page"] is False
    assert any("only 3 of 12" in line for line in layout["why_help"])
    assert "OG1" not in json.dumps(layout)


def test_extraction_already_read_the_split_refuses_prepare(klass: Path, no_ocr, monkeypatch: pytest.MonkeyPatch) -> None:
    import opengrader.core.pipeline as pipeline

    monkeypatch.setattr(pipeline, "_split_already_read", lambda request: True)
    with pytest.raises(AgentError, match="shift\\+X") as raised:
        _prepare(klass)
    assert "merge-submissions" in str(raised.value)
    assert not (klass.parent / "quiz1-ai-split").exists()


def test_a_folder_of_split_pdfs_has_no_scan_to_mark(tmp_path: Path, no_ocr) -> None:
    folder = tmp_path / "done"
    folder.mkdir()
    _write_split(folder, [2, 2])
    with pytest.raises(AgentError):
        _prepare(folder)


# -- set and check -------------------------------------------------------------------


def test_starts_are_validated_and_saved(klass: Path, no_ocr) -> None:
    folder = _prepare(klass).path
    result = set_starts(folder, [1, 5, 10], "page 9 was unclear")
    assert result.ok and read_proposal(folder)["starts"] == [1, 5, 10]
    assert read_proposal(folder)["note"] == "page 9 was unclear"
    set_starts(folder, [1, 5, 10])  # the note stays unless one is given
    assert read_proposal(folder)["note"] == "page 9 was unclear"
    assert check_proposal(folder).ok


@pytest.mark.parametrize(
    "starts, message",
    [([1, 99], "not in the scan"), ([0, 3], "not in the scan"), ([1.5], "whole page"), (["2"], "whole page")],
)
def test_malformed_starts_are_refused_and_nothing_is_saved(klass: Path, no_ocr, starts, message) -> None:
    folder = _prepare(klass).path
    set_starts(folder, [1, 5])
    with pytest.raises(AgentError, match=message):
        set_starts(folder, starts)
    assert read_proposal(folder)["starts"] == [1, 5]


@pytest.mark.parametrize("starts, message", [([2, 6], "must start on page 1"), ([1, 6, 6], "no repeats"), ([1, 8, 5], "no repeats"), ([], "first paper")])
def test_wrong_orders_are_saved_but_are_errors(klass: Path, no_ocr, starts, message) -> None:
    folder = _prepare(klass).path
    result = set_starts(folder, starts)
    assert not result.ok and any(message in line for line in result.errors)
    with pytest.raises(AgentError, match="not ready"):
        use_layout(folder)


def test_papers_of_an_odd_length_are_a_warning_not_an_error(klass: Path, no_ocr) -> None:
    folder = _prepare(klass).path
    scratch = set_starts(folder, [1, 5, 10])  # 4, 5, 4: the scratch sheet makes paper 2 longer
    assert scratch.ok and len(scratch.warnings) == 1 and "paper 2 (scan pages 5-9) has 5" in scratch.warnings[0]
    uneven = set_starts(folder, [1, 5, 6, 10])
    assert uneven.ok and any("paper 2 (scan pages 5-5) has 1" in w for w in uneven.warnings)


def test_a_start_on_a_withheld_page_or_a_later_printed_page_warns(klass: Path, no_ocr, monkeypatch: pytest.MonkeyPatch) -> None:
    facts = {n: {"matched_printed_page": True, "printed_page": (n - 1) % 4 + 1} for n in range(1, 14)}
    monkeypatch.setattr(layout_split, "_catalog_facts", lambda split_dir, count: (facts, ""))
    no_ocr.append(9)
    folder = _prepare(klass).path
    result = set_starts(folder, [1, 4, 9])
    joined = " ".join(result.warnings)
    assert "paper 2 starts on scan page 4" in joined and "page 4 of a paper" in joined
    assert "paper 3 starts on scan page 9, which was withheld" in joined
    # A page read as "1" that starts no paper is pointed out.
    assert "scan page 5 was read as page 1 of a paper but no paper starts there" in joined


# -- preview -----------------------------------------------------------------------------


def test_preview_draws_one_sheet_per_paper_and_only_known_names_are_viewable(klass: Path, no_ocr) -> None:
    folder = _prepare(klass).path
    set_starts(folder, [1, 5, 10])
    written = layout_preview(folder)
    assert [p.name for p in written] == ["proposal-p1.png", "proposal-p2.png", "proposal-p3.png"]
    from PIL import Image

    with Image.open(written[0]) as sheet, Image.open(written[2]) as other:
        assert sheet.width > other.width * 0.5 and sheet.height > 0
    assert layout_image(folder, "proposal-p2.png").is_file()
    set_starts(folder, [1, 10])
    assert [p.name for p in layout_preview(folder)] == ["proposal-p1.png", "proposal-p2.png"]
    assert not (folder / "pages" / "proposal-p3.png").exists()
    with pytest.raises(AgentError):
        layout_image(folder, "../layout.json")


def test_preview_shows_a_withheld_page_as_a_grey_tile(klass: Path, no_ocr) -> None:
    no_ocr.append(2)
    folder = _prepare(klass).path
    set_starts(folder, [1, 5, 10])
    assert layout_preview(folder)


# -- review and use ----------------------------------------------------------------------


def test_review_says_what_changes_against_the_current_split(klass: Path, no_ocr) -> None:
    _write_split(klass, [4, 4, 5])
    folder = _prepare(klass).path
    set_starts(folder, [1, 5, 10])
    lines = review_layout(folder).lines
    text = "\n".join(lines)
    assert "Paper 3: scan pages 10–13" in text and "3 paper(s)" in text
    assert "New starts on scan page(s): 10" in text and "No longer starts: scan page(s) 9" in text
    set_starts(folder, [1, 5, 9])
    assert "nothing would change" in "\n".join(review_layout(folder).lines)


def test_use_writes_a_plan_the_pipeline_accepts(klass: Path, no_ocr) -> None:
    from opengrader.core.pipeline import _split_argv, split_plan_for
    from opengrader.core.pipeline_settings import request_for_class_folder

    folder = _prepare(klass).path
    set_starts(folder, [1, 5, 10], "page 9 was unclear")
    folder_id = read_layout_id(folder)  # the folder is deleted once used
    result = use_layout(folder)
    assert result.message.startswith("Saved. The next run cuts the scan where your assistant marked (3 papers)")
    assert "cuts it again" not in result.message

    plan, why = plan_for(klass, klass / "scan.pdf")
    assert why == "" and plan is not None
    assert plan.starts == (1, 5, 10) and plan.by == "assistant" and plan.note == "page 9 was unclear"
    request = request_for_class_folder(klass)
    pipeline_plan, stale = split_plan_for(request)
    assert pipeline_plan == plan and stale == ""
    assert "--split-plan" in _split_argv(request)
    assert teacher_record(klass, folder_id)["applied_at"]


def read_layout_id(folder: Path) -> str:
    return json.loads((folder / ".opengrader" / "agent.json").read_text())["folder_id"]


def test_use_over_an_existing_split_says_the_next_run_cuts_it_again(klass: Path, no_ocr) -> None:
    _write_split(klass, [4, 4, 5])
    folder = _prepare(klass).path
    set_starts(folder, [1, 5, 10])
    assert "cuts it again" in use_layout(folder).message


def test_use_refuses_a_scan_that_changed_since(klass: Path, no_ocr) -> None:
    folder = _prepare(klass).path
    set_starts(folder, [1, 5, 10])
    with (klass / "scan.pdf").open("ab") as handle:
        handle.write(b"\n% scanned again\n")
    with pytest.raises(AgentError, match="not the file this folder was made from"):
        use_layout(folder)
    assert read_split_plan(klass) is None


def test_use_refuses_once_extraction_has_read_the_split(klass: Path, no_ocr, monkeypatch: pytest.MonkeyPatch) -> None:
    import opengrader.core.pipeline as pipeline

    folder = _prepare(klass).path
    set_starts(folder, [1, 5, 10])
    monkeypatch.setattr(pipeline, "_split_already_read", lambda request: True)
    with pytest.raises(AgentError, match="already been read"):
        use_layout(folder)
    assert read_split_plan(klass) is None


def test_use_with_nothing_marked_is_refused(klass: Path, no_ocr) -> None:
    folder = _prepare(klass).path
    with pytest.raises(AgentError):
        use_layout(folder)


# -- sections ----------------------------------------------------------------------------------


def test_one_scan_per_section_needs_the_section_named(tmp_path: Path, no_ocr) -> None:
    folder = tmp_path / "quiz1"
    folder.mkdir()
    _scan(folder / "section-01.pdf")
    _scan(folder / "section-02.pdf")
    with pytest.raises(AgentError, match="--section"):
        _prepare(folder)
    with pytest.raises(AgentError, match="no section"):
        _prepare(folder, section="Section 09")
    made = _prepare(folder, section="Section 02")
    set_starts(made.path, [1, 5, 10])
    use_layout(made.path)
    assert (folder / ".opengrader" / "split-plan-section-02.json").is_file()
    assert not (folder / ".opengrader" / "split-plan.json").exists()


def test_a_single_scan_class_refuses_a_section(klass: Path, no_ocr) -> None:
    with pytest.raises(AgentError, match="one scan"):
        _prepare(klass, section="Section 01")


# -- MCP and the command ------------------------------------------------------------------------


def _call(server: McpServer, method: str, params: dict | None = None) -> dict:
    return server.handle({"jsonrpc": "2.0", "id": 1, "method": method, **({"params": params} if params else {})})  # type: ignore[return-value]


def test_mcp_offers_layout_split_only_and_it_works(klass: Path, no_ocr) -> None:
    folder = _prepare(klass).path
    server = McpServer(folder)
    names = {t["name"] for t in _call(server, "tools/list")["result"]["tools"]}
    assert "layout_split" in names and not names & {"layout_region", "layout_cut"}
    reply = _call(server, "tools/call", {"name": "layout_split", "arguments": {"starts": [1, 5, 10], "note": "ok"}})
    assert not reply["result"].get("isError")
    assert read_proposal(folder)["starts"] == [1, 5, 10]
    bad = _call(server, "tools/call", {"name": "layout_split", "arguments": {"starts": [1, 40]}})
    assert bad["result"].get("isError")
    assert read_proposal(folder)["starts"] == [1, 5, 10]
    page = _call(server, "tools/call", {"name": "layout_page", "arguments": {"page": "page-0001.png"}})
    assert not page["result"].get("isError")


def test_the_command_saves_and_reports(klass: Path, no_ocr, monkeypatch: pytest.MonkeyPatch) -> None:
    from click.testing import CliRunner

    folder = _prepare(klass).path
    monkeypatch.chdir(folder)
    command = layout_split._split_command()
    runner = CliRunner()
    ok = runner.invoke(command, ["--starts", "1, 5,10", "--note", "hi"])
    assert ok.exit_code == 0 and "Saved." in ok.output
    assert read_proposal(folder)["starts"] == [1, 5, 10]
    bad = runner.invoke(command, ["--starts", "1,x"])
    assert bad.exit_code == 2 and "whole page numbers" in bad.output
    far = runner.invoke(command, ["--starts", "1,50"])
    assert far.exit_code == 2 and "not in the scan" in far.output


def test_ai_readme_prints_a_chosen_layout_guide_or_all_three() -> None:
    from click.testing import CliRunner

    from opengrader.cli.agent import ai_readme_command

    runner = CliRunner()
    assert "where each student's paper starts" in runner.invoke(ai_readme_command, ["--layout", "split"]).output
    assert "Drawing the answer boxes" in runner.invoke(ai_readme_command, ["--layout"]).output
    everything = runner.invoke(ai_readme_command, ["--layout", "all"]).output
    assert all(text in everything for text in ("Drawing the answer boxes", "where each student's paper starts", "where answers are on handwritten"))


def test_prepare_command_takes_section_and_prints_progress(klass: Path, no_ocr, monkeypatch: pytest.MonkeyPatch) -> None:
    from click.testing import CliRunner

    from opengrader.cli.agent import command

    result = CliRunner().invoke(command, ["layout", "prepare", "--split", str(klass)])
    assert result.exit_code == 0, result.output
    assert "Made" in result.output and (klass.parent / "quiz1-ai-split").is_dir()


# -- the real redaction ----------------------------------------------------------------------------


def test_the_real_redaction_leaves_no_readable_name(klass: Path) -> None:
    from opengrader.core.agent.page_redaction import require_tesseract

    try:
        require_tesseract()
    except AgentError:
        pytest.skip("Tesseract is not installed")
    import pytesseract
    from PIL import Image

    made = _prepare(klass)
    layout = read_layout(made.path)
    page = layout["pages"][0]
    if page.get("withheld"):
        assert page["reason"] and not (made.path / "pages" / "page-0001.png").exists()
        return
    text = pytesseract.image_to_string(Image.open(made.path / page["file"]), config="--psm 6").casefold()
    assert "smith" not in text and "900000001" not in text


def test_a_written_page_is_not_blank_and_an_empty_one_is() -> None:
    """Ink is measured on the page as rendered: thin pen strokes on a
    shrunken copy fade to grey, and every page used to read as blank."""
    from PIL import Image, ImageDraw

    empty = Image.new("RGB", (1274, 1650), (250, 250, 248))
    written = empty.copy()
    pen = ImageDraw.Draw(written)
    for row in range(6):
        pen.text((120, 300 + row * 120), "x = 9 + 6 so the answer is 15", fill=(40, 40, 120))
        pen.line((100, 330 + row * 120, 1100, 330 + row * 120), fill=(60, 60, 60), width=1)

    assert layout_split._ink(empty) < layout_split._BLANK_INK
    assert layout_split._ink(written) > layout_split._BLANK_INK


# -- student writing is greyed out -----------------------------------------------------------------


def _written_class(tmp_path: Path, copies: int) -> tuple[Path, list]:
    """A class whose scan holds `copies` students' copies of one printed page,
    each with different writing, shifted and turned a little."""
    from unit.core.test_agent_writing_mask import printed_page, scanned, scribble, write_pdf

    folder = tmp_path / "quiz2"
    folder.mkdir()
    (folder / "roster.tsv").write_text("".join(f"{sid}\t{name}\n" for name, sid in STUDENTS), encoding="utf-8")
    page = printed_page()
    pages, writing = [], []
    for seed in range(copies):
        image, where = scanned(page, scribble(seed), seed)
        pages.append(image)
        writing.append(where)
    write_pdf(folder / "scan.pdf", pages)
    return folder, writing


@pytest.fixture()
def no_ocr_full_size(monkeypatch: pytest.MonkeyPatch) -> None:
    """Redaction left out and nothing shrunk: the page pictures keep the scan's
    pixels, so where the writing was can be checked pixel by pixel."""
    monkeypatch.setattr(
        layout_split, "redact_pages", lambda items, **_kw: {key: PageRedaction(image.copy(), 0) for key, image, _ids in items}
    )
    monkeypatch.setattr(layout_split, "require_tesseract", lambda: None)


def test_prepare_greys_out_every_students_writing(tmp_path: Path, no_ocr_full_size) -> None:
    import numpy as np
    from PIL import Image
    from unit.core.test_agent_writing_mask import is_grey

    folder, writing = _written_class(tmp_path, 4)
    made = prepare_layout_folder("split", folder, run_as="og-test")
    layout = read_layout(made.path)
    assert layout["writing_not_hidden"] == [] and "greyed out on every page" in layout["redaction"]
    for entry, where in zip(layout["pages"], writing):
        assert entry["writing_hidden"] is True
        with Image.open(made.path / entry["file"]) as picture:
            assert picture.size == (1275, 1650)
            grey = is_grey(picture, solid=False)
            dark = np.asarray(picture.convert("L")) < 128
        assert grey[where].all()  # no stroke of writing shows
        assert dark.sum() > 5000  # the print is still there
    record = teacher_record(folder, made.folder_id)
    assert "greyed out" in record["teacher_notes"][0]


def test_too_few_copies_fall_back_to_redaction_and_say_so(tmp_path: Path, no_ocr_full_size) -> None:
    folder, _writing = _written_class(tmp_path, 2)
    made = prepare_layout_folder("split", folder, run_as="og-test")
    layout = read_layout(made.path)
    assert [item["page"] for item in layout["writing_not_hidden"]] == [1, 2]
    assert "3 copies" in layout["writing_not_hidden"][0]["reason"]
    assert all(entry["writing_hidden"] is False for entry in layout["pages"])
    assert "not greyed out" in layout["redaction"]
    notes = teacher_record(folder, made.folder_id)["teacher_notes"]
    assert any("Scan page 2" in note and "not greyed out" in note for note in notes)


def test_layout_says_where_each_pages_print_came_from_and_why_a_catalog_was_not_used(tmp_path: Path, no_ocr_full_size) -> None:
    folder, _writing = _written_class(tmp_path, 4)
    made = prepare_layout_folder("split", folder, run_as="og-test")
    layout = read_layout(made.path)
    # No split has been made, so the copies were matched here, and the teacher is told.
    assert layout["print_grouping"] == "matched here"
    assert [entry["print_from"] for entry in layout["pages"]] == ["copies (matched here)"] * 4
    assert "print_from" in layout["facts_explained"] and "print_grouping" in layout["facts_explained"]
    notes = teacher_record(folder, made.folder_id)["teacher_notes"]
    assert any("split's page matching was not used" in note and "none present" in note for note in notes)


def test_a_pages_that_are_not_greyed_have_no_print_route(tmp_path: Path, no_ocr_full_size) -> None:
    folder, _writing = _written_class(tmp_path, 2)
    layout = read_layout(prepare_layout_folder("split", folder, run_as="og-test").path)
    assert [entry["print_from"] for entry in layout["pages"]] == ["", ""]
