from pathlib import Path

import fitz
from pypdf import PdfReader

from opengrader.cli import submission_splitter
from opengrader.core.submissions.extra_pages import (
    read_extra_pages_map,
)
from unit.cli.test_submission_splitter import _messages, _no_ollama, _numbered_bundle, _ocr_page_numbers, _record_reorder_calls, _split_with_plan, _unreadable_catalog, _write_plan, upright


def test_a_blank_template_makes_an_ocr_reading_actionable(
    tmp_path: Path, monkeypatch
) -> None:
    _no_ollama(monkeypatch)
    _ocr_page_numbers(monkeypatch, [1, 3, 2])
    reordered = _record_reorder_calls(monkeypatch)

    submission_splitter.run_cli(
        [
            "--input", str(_numbered_bundle(tmp_path / "scans.pdf", [1, 3, 2])),
            "--output", str(tmp_path / "split"),
            "--split", "every-n",
            "--pages-per-submission", "3",
            "--blank-template", str(_numbered_bundle(tmp_path / "blank.pdf", [1, 2, 3])),
        ],
        status_callback=lambda _message: None,
    )

    assert reordered, "a template should authorize the correction"


def test_a_blank_template_is_the_fallback_cut_size_when_no_page_count_is_given(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    bundle = _numbered_bundle(tmp_path / "scans.pdf", [1, 2, 3] * 3)
    template = _numbered_bundle(tmp_path / "blank.pdf", [1, 2, 3])
    _unreadable_catalog(monkeypatch, bundle, pages=9, length=3)
    out = tmp_path / "split"

    submission_splitter.run_cli(
        ["--input", str(bundle), "--output", str(out), "--blank-template", str(template)],
        status_callback=lambda _message: None,
    )

    assert [len(PdfReader(str(pdf)).pages) for pdf in sorted(out.glob("*.pdf"))] == [3, 3, 3]
    assert "cut every 3 pages instead" in capsys.readouterr().err


def test_every_n_takes_its_page_count_from_the_blank_template(tmp_path: Path) -> None:
    bundle = _numbered_bundle(tmp_path / "scans.pdf", [1, 2, 3] * 2)
    template = _numbered_bundle(tmp_path / "blank.pdf", [1, 2, 3])
    out = tmp_path / "split"
    messages: list[str] = []

    submission_splitter.run_cli(
        ["--input", str(bundle), "--output", str(out), "--split", "every-n", "--blank-template", str(template)],
        status_callback=messages.append,
    )

    assert [len(PdfReader(str(pdf)).pages) for pdf in sorted(out.glob("*.pdf"))] == [3, 3]
    assert "the length of the blank template" in _messages(messages)


# --- Cutting where a split plan says each paper starts ----------------------


def _image_only_bundle(path: Path, pages: int) -> Path:
    """A scan with no text layer: every page is one picture."""
    doc = fitz.open()
    for index in range(pages):
        page = doc.new_page(width=612, height=792)
        pixmap = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 60, 80), False)
        pixmap.set_rect(pixmap.irect, (255, 255, 255))
        pixmap.set_rect(fitz.IRect(5, 5 + index % 60, 55, 15 + index % 60), (0, 0, 0))
        page.insert_image(page.rect, pixmap=pixmap)
    doc.save(str(path))
    doc.close()
    return path


def test_a_split_plan_cuts_where_it_says_each_paper_starts(tmp_path: Path, monkeypatch) -> None:
    from opengrader.core.pages.split_review import pending_split_findings
    from opengrader.core.submissions.splitter import read_scan_warnings

    _no_ollama(monkeypatch)
    bundle = _image_only_bundle(tmp_path / "scans.pdf", 18)
    plan = _write_plan(tmp_path / "split-plan.json", bundle, (1, 7, 12))
    out = tmp_path / "split"

    _split_with_plan(bundle, out, plan, "--pages-per-submission", "6", "--extra-work-pages")

    written = sorted(out.glob("*.pdf"))
    assert [pdf.name for pdf in written] == [
        "submission-0001.pdf", "submission-0002.pdf", "submission-0003.pdf",
    ]
    assert [len(PdfReader(str(pdf)).pages) for pdf in written] == [6, 5, 7]
    # The same sidecars and review as a cut every N pages: a paper of the
    # wrong length is flagged, so a wrong plan still waits for a person.
    assert read_scan_warnings(written[0]) == ()
    assert "incomplete scan" in read_scan_warnings(written[1])[0]
    assert read_extra_pages_map(out).keys() == {p.stem for p in written}
    assert {name for f in pending_split_findings(out) for name in f.names} >= {
        "submission-0002", "submission-0003",
    }
