"""Hiding a student's writing on a page while keeping the print (`writing_mask`).

The pages are drawn here: a "printed" page of text, copies of it with
different scribbled "handwriting" in the answer areas, each copy shifted and
turned a little as a scanner would. Every assertion is on pixels, never on
OCR: the scribbles must be wholly under grey blocks, the print mostly left
alone.
"""

from __future__ import annotations

import io
import random
from pathlib import Path

import numpy as np
import pytest
from PIL import Image, ImageDraw, ImageFont

from opengrader.core.agent import writing_mask
from opengrader.core.agent.writing_mask import (
    MIN_COPIES,
    WRITING_RGB,
    ScanPrint,
    TemplatePrint,
    class_templates,
    mask_freeform_page,
    mask_writing,
)
from opengrader.core.pdf_utils import REDACTION_RGB

SIZE = (1275, 1650)  # US Letter at 150 dpi: a PDF page of 612 x 792 points renders to this
DPI = 150
# Where students write: below each question.
ANSWER_AREAS = [(250, 520, 1100, 640), (250, 880, 1100, 1000), (250, 1240, 1100, 1360)]


def printed_page() -> Image.Image:
    """A page of print with enough text for pages to be lined up by it."""
    page = Image.new("L", SIZE, 255)
    pen = ImageDraw.Draw(page)
    big, small = ImageFont.load_default(size=44), ImageFont.load_default(size=28)
    pen.text((380, 120), "CS 101: Quiz 5 (A)", fill=0, font=big)
    pen.text((150, 240), "Instructions: closed book, closed notes. Write each answer below.", fill=0, font=small)
    questions = [
        "1. (10 pts) What is nine plus six? Show the working.",
        "2. (10 pts) What does CPU stand for, in a few words?",
        "3. (15 pts) Which of these is a sorting algorithm and why?",
    ]
    for (x0, y0, _x1, _y1), question in zip(ANSWER_AREAS, questions):
        pen.text((150, y0 - 150), question, fill=0, font=small)
        pen.text((150, y0 - 105), "Answer in the space below; continue overleaf if needed.", fill=0, font=small)
    pen.line((150, 200, 1125, 200), fill=0, width=3)
    pen.text((620, 1540), "1", fill=0, font=big)
    return page


def scribble(seed: int, areas=ANSWER_AREAS) -> Image.Image:
    """'Handwriting': a few words of random pen strokes in each area (a mask: 255 = ink)."""
    rng = random.Random(seed)
    layer = Image.new("L", SIZE, 0)
    pen = ImageDraw.Draw(layer)
    for x0, y0, x1, y1 in areas:
        x = x0 + rng.randint(0, 80)
        for _word in range(rng.randint(2, 4)):
            width = rng.randint(80, 200)
            if x + width > x1:
                break
            points, px = [], x
            base = rng.randint(y0 + 30, y1 - 40)
            while px < x + width:
                points.append((px, base + rng.randint(-22, 22)))
                px += rng.randint(5, 12)
            pen.line(points, fill=255, width=3)
            x += width + rng.randint(30, 60)
    return layer


def scanned(page: Image.Image, ink: Image.Image, seed: int, *, turn: bool = True) -> tuple[Image.Image, np.ndarray]:
    """The page with the writing on it, shifted and turned a little as a
    scanner would; and where the writing is on the result."""
    rng = random.Random(seed)
    written = page.copy()
    written.paste(40, mask=ink)
    angle = rng.uniform(-0.6, 0.6) if turn else 0.0
    shift = (rng.randint(-6, 6), rng.randint(-6, 6)) if turn else (0, 0)
    out = written.rotate(angle, resample=Image.Resampling.BILINEAR, translate=shift, fillcolor=255)
    where = ink.rotate(angle, resample=Image.Resampling.NEAREST, translate=shift, fillcolor=0)
    return out.convert("RGB"), np.asarray(where) > 0


def write_pdf(path: Path, images: list[Image.Image]) -> Path:
    import fitz

    doc = fitz.open()
    for image in images:
        buffer = io.BytesIO()
        image.convert("RGB").save(buffer, format="PNG")
        doc.new_page(width=612, height=792).insert_image(fitz.Rect(0, 0, 612, 792), stream=buffer.getvalue())
    doc.save(str(path))
    doc.close()
    return path


def render(pdf: Path, index: int) -> Image.Image:
    import fitz

    from opengrader.core.pdf_utils import render_page_to_image

    with fitz.open(str(pdf)) as doc:
        return render_page_to_image(doc, index, dpi=DPI, cache=False)[0].convert("RGB")


def is_grey(image: Image.Image, *, solid: bool = True) -> np.ndarray:
    """Pixels inside a solid grey block (a 5x5 patch of the block's grey: an
    anti-aliased edge of print can be that grey too, never a patch of it)."""
    import cv2

    pixels = np.asarray(image.convert("RGB")).astype(int)
    grey = np.all(np.abs(pixels - np.array(WRITING_RGB)) <= 2, axis=2).astype(np.uint8)
    if not solid:  # every pixel of the grey (writing checks: a stroke at a block's edge)
        return grey > 0
    return cv2.erode(grey, np.ones((5, 5), np.uint8), borderValue=1) > 0


def assert_writing_hidden(masked: Image.Image, writing: np.ndarray) -> None:
    grey = is_grey(masked, solid=False)
    # Every pixel of every stroke is under a grey block (rendering may move
    # a stroke's anti-aliased edge by a pixel: those are covered by padding).
    assert grey[writing].mean() == 1.0, f"{(~grey[writing]).sum()} writing pixels left uncovered"


def print_kept(masked: Image.Image, page: Image.Image, writing: np.ndarray) -> float:
    """Share of the print's dark pixels (away from the writing) still dark."""
    ink = np.asarray(page.convert("L")) < 128
    near_writing = writing_mask._grow(writing, 40)
    kept = np.asarray(masked.convert("L")) < 128
    region = ink & ~near_writing
    return float(kept[region].mean())


@pytest.fixture(scope="module")
def printed() -> Image.Image:
    return printed_page()


# -- copies of a printed page -----------------------------------------------------


@pytest.fixture(scope="module")
def copies_scan(tmp_path_factory: pytest.TempPathFactory, printed: Image.Image):
    """Four students' copies of one printed page, and a scratch sheet."""
    folder = tmp_path_factory.mktemp("copies")
    pages, writing = [], []
    for seed in range(4):
        image, where = scanned(printed, scribble(seed), seed)
        pages.append(image)
        writing.append(where)
    scratch_ink = scribble(99, areas=[(150, 200, 1100, 1400)])
    scratch, scratch_where = scanned(Image.new("L", SIZE, 255), scratch_ink, 99, turn=False)
    pages.append(scratch)
    writing.append(scratch_where)
    pdf = write_pdf(folder / "scan.pdf", pages)
    return pdf, writing


def test_copies_tell_print_from_writing(copies_scan, printed: Image.Image) -> None:
    pdf, writing = copies_scan
    scan_print = ScanPrint.build(pdf, 5, dpi=DPI)
    for number in range(1, 5):
        assert scan_print.plan(number).kind == "copies", number
        result = scan_print.mask(number, render(pdf, number - 1))
        assert result.image is not None and result.reference == "copies" and result.blocks >= 1
        assert_writing_hidden(result.image, writing[number - 1])
        assert print_kept(result.image, scanned(printed, Image.new("L", SIZE, 0), number - 1)[0], writing[number - 1]) > 0.9


def test_a_scratch_sheet_is_all_writing(copies_scan) -> None:
    pdf, writing = copies_scan
    scan_print = ScanPrint.build(pdf, 5, dpi=DPI)
    assert scan_print.plan(5).kind == "no-print"
    result = scan_print.mask(5, render(pdf, 4))
    assert result.image is not None and result.reference == "no-print"
    assert_writing_hidden(result.image, writing[4])


def test_two_copies_cannot_tell_print_from_writing(tmp_path: Path, printed: Image.Image) -> None:
    pdf = write_pdf(tmp_path / "scan.pdf", [scanned(printed, scribble(seed), seed)[0] for seed in range(MIN_COPIES - 1)])
    scan_print = ScanPrint.build(pdf, MIN_COPIES - 1, dpi=DPI)
    for number in (1, 2):
        result = scan_print.mask(number, render(pdf, number - 1))
        assert result.image is None and str(MIN_COPIES) in result.reason and "copies" in result.reason


def test_a_blank_template_is_the_print_for_a_single_copy(tmp_path: Path, printed: Image.Image) -> None:
    template = write_pdf(tmp_path / "template.pdf", [printed])
    image, where = scanned(printed, scribble(5), 5)
    pdf = write_pdf(tmp_path / "scan.pdf", [image])
    scan_print = ScanPrint.build(pdf, 1, dpi=DPI, templates=[template])
    assert scan_print.plan(1).kind == "template"
    result = scan_print.mask(1, render(pdf, 0))
    assert result.image is not None and result.reference == "template"
    assert_writing_hidden(result.image, where)
    assert print_kept(result.image, scanned(printed, Image.new("L", SIZE, 0), 5)[0], where) > 0.9


def test_writing_over_print_is_hidden_with_the_print_under_it(printed: Image.Image) -> None:
    """A stroke across a printed line: the whole patch is one grey block."""
    ink = Image.new("L", SIZE, 0)
    ImageDraw.Draw(ink).line([(140, 360), (700, 390), (900, 340)], fill=255, width=4)  # through question 1's text
    image, where = scanned(printed, ink, 0, turn=False)
    print_mask = writing_mask.print_from_template(printed, dpi=DPI)
    masked, blocks = mask_writing(image, print_mask, dpi=DPI)
    assert blocks >= 1
    # Where the stroke leaves the print it is hidden. What still shows lies
    # on printed ink, or is a speck of a few pixels between two printed words
    # (dropped as dust: unreadable) — never a readable stretch of the stroke.
    shown = where & ~is_grey(masked, solid=False) & ~print_mask
    assert shown.sum() <= 0.01 * where.sum()


def test_grey_is_not_the_identity_black() -> None:
    assert sum(abs(a - b) for a, b in zip(WRITING_RGB, REDACTION_RGB)) > 200


def test_dust_is_not_painted(printed: Image.Image) -> None:
    image = printed.convert("RGB")
    pen = ImageDraw.Draw(image)
    for x, y in [(900, 700), (300, 1450), (1000, 1100)]:
        pen.point((x, y), fill=(0, 0, 0))
    masked, blocks = mask_writing(image, writing_mask.print_from_template(printed, dpi=DPI), dpi=DPI)
    assert blocks == 0 and not is_grey(masked).any()


# -- a page written from scratch (cuts) -------------------------------------------------


def test_cuts_keep_the_margin_numbers_and_hide_the_answers() -> None:
    page = Image.new("L", SIZE, 255)
    pen = ImageDraw.Draw(page)
    font = ImageFont.load_default(size=40)
    numbers = []
    for row, y in enumerate((200, 600, 1000), start=1):
        pen.text((70, y), f"{row}.", fill=0, font=font)
        numbers.append((60, y - 5, 130, y + 50))
    answers = scribble(3, areas=[(220, 180, 1150, 330), (220, 580, 1150, 730), (220, 980, 1150, 1130)])
    image, where = scanned(page, answers, 0, turn=False)
    result = mask_freeform_page(image, dpi=DPI)
    assert result.image is not None and result.kept == 3 and result.blocks >= 3
    assert_writing_hidden(result.image, where)
    kept = np.asarray(result.image.convert("L"))
    for x0, y0, x1, y1 in numbers:
        assert (kept[y0:y1, x0:x1] < 128).sum() > 30  # the number is still there, in ink
        assert not is_grey(result.image)[y0:y1, x0:x1].any()


def test_cuts_hide_a_long_line_that_starts_in_the_margin() -> None:
    """Only small marks are kept: a line of writing from the margin is not a number."""
    ink = Image.new("L", SIZE, 0)
    ImageDraw.Draw(ink).line([(60, 400), (400, 420), (900, 390)], fill=255, width=4)
    image, where = scanned(Image.new("L", SIZE, 255), ink, 0, turn=False)
    result = mask_freeform_page(image, dpi=DPI)
    assert result.kept == 0
    assert_writing_hidden(result.image, where)


def test_cuts_keep_a_matching_templates_print(tmp_path: Path, printed: Image.Image) -> None:
    templates = TemplatePrint.load([write_pdf(tmp_path / "blank.pdf", [printed])], dpi=DPI)
    image, where = scanned(printed, scribble(7), 7)
    result = mask_freeform_page(image, dpi=DPI, templates=templates)
    assert result.reference == "template"
    assert_writing_hidden(result.image, where)
    assert print_kept(result.image, scanned(printed, Image.new("L", SIZE, 0), 7)[0], where) > 0.85


def test_class_templates_finds_each_version_and_never_the_scan(tmp_path: Path) -> None:
    for name in ("template-vA.pdf", "template-vB.pdf", "blank quiz.pdf", "scan.pdf", "notes.txt"):
        (tmp_path / name).write_bytes(b"%PDF-1.4\n")
    found = [p.name for p in class_templates(tmp_path, exclude=[tmp_path / "blank quiz.pdf"])]
    assert found == ["template-vA.pdf", "template-vB.pdf"]


# -- the split stage's page catalog ------------------------------------------------------


def _save_catalog_of(scan_pdf: Path, matched: ScanPrint, directory: Path, *, pages: int | None = None, pdf: Path | None = None) -> Path:
    """A real catalog file (written by `save_catalog`) that says what `matched`
    worked out for itself: its groups and each page's homography onto its
    group's first page. `pdf` is the file the catalog names (default: the
    scan); `pages` cuts it short."""
    from opengrader.core.pages.catalog import PageCatalog, PageGroup, PageMatch, ScanPage, save_catalog
    from opengrader.core.pages.layout import page_layout

    named = pdf or scan_pdf
    count = pages or len(matched.plans)
    groups: dict[str, PageGroup] = {}
    matches: list[PageMatch] = []
    for number in range(1, count + 1):
        plan = matched.plans[number]
        in_group = plan.kind == "copies"
        if in_group and plan.group not in groups:
            groups[plan.group] = PageGroup(
                id=plan.group, reference=ScanPage(named, number - 1), reference_turns=0,
                layout=page_layout((), printed_only=True), copies_read=2,
            )
        matches.append(PageMatch(ScanPage(named, number - 1), plan.group if in_group else None, plan.homography if in_group else None, 100))
    save_catalog(PageCatalog(groups=groups, matches=matches), directory)
    return directory


def test_a_catalog_of_this_scan_is_used_and_masks_as_well_as_matching_here(copies_scan, printed: Image.Image, tmp_path: Path) -> None:
    pdf, writing = copies_scan
    here = ScanPrint.build(pdf, 5, dpi=DPI)
    assert here.source == "matched here" and here.catalog_refused == "none present"  # no catalog dir was given
    catalog_dir = _save_catalog_of(pdf, here, tmp_path / "pages")
    via_catalog = ScanPrint.build(pdf, 5, dpi=DPI, catalog_dir=catalog_dir)
    assert via_catalog.source == "catalog" and via_catalog.catalog_refused == ""
    assert [via_catalog.plan(n).kind for n in range(1, 6)] == ["copies"] * 4 + ["no-print"]
    assert {len(copies) for _size, copies in via_catalog.groups.values()} == {4}
    for number in range(1, 5):
        image = render(pdf, number - 1)
        a, b = via_catalog.mask(number, image), here.mask(number, image)
        assert a.image is not None and b.image is not None and a.reference == b.reference == "copies"
        assert_writing_hidden(a.image, writing[number - 1])
        assert print_kept(a.image, scanned(printed, Image.new("L", SIZE, 0), number - 1)[0], writing[number - 1]) > 0.9
        grey_a, grey_b = is_grey(a.image, solid=False), is_grey(b.image, solid=False)
        assert (grey_a & grey_b).sum() / (grey_a | grey_b).sum() > 0.95


def test_a_catalog_that_cannot_be_used_is_refused_with_the_reason_and_matching_here_takes_over(copies_scan, tmp_path: Path) -> None:
    import shutil

    pdf, _writing = copies_scan
    here = ScanPrint.build(pdf, 5, dpi=DPI)
    other = shutil.copy(pdf, tmp_path / "other-scan.pdf")
    broken = tmp_path / "broken"
    broken.mkdir()
    (broken / "catalog.json").write_text('{"version": -1}')
    cases = {
        "none present": tmp_path / "empty",
        "of another scan": _save_catalog_of(pdf, here, tmp_path / "other", pdf=Path(other)),
        "wrong page count": _save_catalog_of(pdf, here, tmp_path / "short", pages=4),
        "unreadable (ValueError)": broken,
    }
    (tmp_path / "empty").mkdir()
    for reason, directory in cases.items():
        result = ScanPrint.build(pdf, 5, dpi=DPI, catalog_dir=directory)
        assert result.catalog_refused == reason
        assert result.source == "matched here"
        assert [result.plan(n).kind for n in range(1, 5)] == ["copies"] * 4  # still masked, by the fallback
