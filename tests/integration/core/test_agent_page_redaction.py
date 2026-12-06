"""Painting names, IDs and QR codes out of whole pages before an assistant sees them."""

from __future__ import annotations

import io
from pathlib import Path

import pytest

from opengrader.core.agent import page_redaction
from opengrader.core.agent.common import AgentError
from opengrader.core.agent.page_redaction import redact_page, redact_pages
from unit.core.test_agent_page_redaction import ROSTER, _page


def _tesseract_works() -> bool:
    try:
        page_redaction.require_tesseract()
        return True
    except AgentError:
        return False


needs_tesseract = pytest.mark.skipif(not _tesseract_works(), reason="Tesseract is not installed")


def _read(image) -> str:
    import pytesseract

    return "\n".join(pytesseract.image_to_string(image, config=f"--psm {psm}") for psm in (11, 6))


def _nothing_identifying(image) -> bool:
    from opengrader.core.agent.crop_check import find_identity

    text = _read(image)
    return not any(find_identity(text, name=name, student_id=sid) for name, sid in ROSTER)


@needs_tesseract
def test_a_labelled_header_is_painted_and_cannot_be_read_again() -> None:
    page = _page([(100, 150, "Name: Jane Smith    ID: 123456789"), (100, 900, "1. A loop repeats code.")])
    assert not _nothing_identifying(page)  # the test page does show them

    result = redact_page(page, identities=ROSTER)

    assert result.image is not None and result.painted >= 1
    assert "header" in result.layers
    assert _nothing_identifying(result.image)
    assert "loop" in _read(result.image)  # the answer is still there


@needs_tesseract
def test_a_name_written_mid_page_without_a_label_is_painted() -> None:
    page = _page([(100, 900, "The answer is 42   Jane Smith"), (100, 1100, "Recursion calls itself.")])

    result = redact_page(page, identities=ROSTER)

    assert result.image is not None
    assert "name" in result.layers and "header" not in result.layers
    assert _nothing_identifying(result.image)


@needs_tesseract
def test_a_long_number_is_painted_with_no_roster() -> None:
    page = _page([(100, 900, "my number 555123987 here")])

    result = redact_page(page)

    assert result.image is not None and result.layers == ("long-number",)
    assert "555123987" not in _read(result.image).replace(" ", "")


@needs_tesseract
def test_an_opengrader_qr_code_is_painted_and_no_longer_decodes() -> None:
    from PIL import Image

    from opengrader.core.ocr.qr_reader import read_codes_from_image
    from opengrader.core.qr_codes import OpengraderCode, render_qr_png

    page = _page([(100, 900, "Answer: binary search")])
    code = Image.open(io.BytesIO(render_qr_png(OpengraderCode(student_id="123456789", page=1, total_pages=2), scale=8)))
    page.paste(code.convert("RGB"), (page.width - code.width - 40, 40))
    assert read_codes_from_image(page)  # readable before

    result = redact_page(page)

    assert result.image is not None and "qr" in result.layers
    assert read_codes_from_image(result.image) == []
    # The corner square the code sat in is painted whole.
    corner = result.image.crop((round(page.width * 0.76), 2, page.width - 2, round(page.height * 0.19)))
    assert corner.getcolors() == [(corner.width * corner.height, page_redaction.REDACTION_RGB)]


@needs_tesseract
def test_an_answer_without_identity_is_left_alone() -> None:
    page = _page([(100, 900, "Answer: a stack is last in first out."), (100, 1000, "The year 2024 had 365 days.")])

    result = redact_page(page, identities=ROSTER)

    assert result.image is not None and result.painted == 0 and result.layers == ()
    assert result.image.tobytes() == page.tobytes()


@needs_tesseract
def test_a_page_whose_name_is_still_readable_is_withheld(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(page_redaction, "_paint", lambda _page, _boxes: None)
    page = _page([(100, 900, "The answer is 42   Jane Smith")])

    result = redact_page(page, identities=ROSTER)

    assert result.image is None
    assert result.withheld_reason == "the student's name could still be read after redaction"


@needs_tesseract
def test_a_long_number_still_readable_is_withheld_with_no_roster(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(page_redaction, "_paint", lambda _page, _boxes: None)

    result = redact_page(_page([(100, 900, "my number 555123987 here")]))

    assert result.image is None and "long number" in result.withheld_reason


@needs_tesseract
def test_max_side_downscales_after_painting_and_the_callers_image_is_untouched() -> None:
    page = _page([(100, 900, "my number 555123987 here")])
    before = page.tobytes()

    result = redact_page(page, max_side=800)

    assert result.image is not None and max(result.image.size) == 800
    assert result.image.size == (618, 800)
    assert "long-number" in result.layers
    assert page.tobytes() == before


@needs_tesseract
def test_redact_pages_returns_every_key() -> None:
    pages = [
        ("p1", _page([(100, 900, "Jane Smith")], size=(850, 1100)), ROSTER),
        ("p2", _page([(100, 300, "plain answer")], size=(850, 1100)), ()),
        ("p3", _page([], size=(850, 1100)), ROSTER),
    ]

    results = redact_pages(pages, jobs=2, max_side=400)

    assert list(results) == ["p1", "p2", "p3"]
    assert all(r.image is not None and max(r.image.size) == 400 for r in results.values())
    assert "name" in results["p1"].layers and results["p3"].painted == 0
    assert redact_pages([]) == {}


# -- the pure parts ------------------------------------------------------------


# -- writing above a printed label (a real scan did this) ----------------------


def _hand_font(size: int):  # noqa: ANN202
    from PIL import ImageFont
    return ImageFont.truetype(Path(__file__).parents[2] / "fonts" / "PatrickHand-Regular.ttf", size)


def _writing_boxes() -> list[tuple[int, int, int, int]]:
    """Where the ink of the handwriting in `_written_above_the_rule` lies."""
    from PIL import Image, ImageDraw, ImageOps

    boxes = []
    for xy, text, size in (((500, 318), "Priya Shah", 46), ((500, 428), "302918475", 40)):
        alone = Image.new("L", (1274, 1650), 255)
        ImageDraw.Draw(alone).text(xy, text, fill=0, font=_hand_font(size))
        boxes.append(ImageOps.invert(alone).getbbox())
    return boxes


def _written_above_the_rule():  # noqa: ANN202
    """A header like the cs101 sample: small printed labels at the left of a
    rule, the student's writing sitting on the rule a line higher."""
    from PIL import Image, ImageDraw, ImageFont

    page = Image.new("RGB", (1274, 1650), "white")
    pen = ImageDraw.Draw(page)
    printed = ImageFont.load_default(size=22)
    pen.text((480, 265), "CS 101: Quiz 5 (A)", fill="black", font=ImageFont.load_default(size=30))
    pen.text((340, 360), "Name", fill="black", font=printed)
    pen.line((480, 384, 910, 384), fill="black", width=2)
    pen.text((500, 318), "Priya Shah", fill=(40, 40, 120), font=_hand_font(46))
    pen.text((340, 462), "Student ID", fill="black", font=printed)
    pen.line((480, 486, 910, 486), fill="black", width=2)
    pen.text((500, 428), "302918475", fill=(40, 40, 120), font=_hand_font(40))
    pen.text((100, 900), "1. (10 pts) What is 9 plus 6?   15", fill="black", font=printed)
    return page


@needs_tesseract
@pytest.mark.parametrize("identities", [(), [("Priya Shah", "302918475")]], ids=["no roster", "roster"])
def test_writing_above_a_printed_name_label_is_painted(identities) -> None:  # noqa: ANN001
    page = _written_above_the_rule()
    assert "Priya" in _read(page)  # the test page does show it

    result = redact_page(page, identities=identities)

    assert result.image is not None
    # Every pixel of ink the student wrote in the header is under paint
    # (before the label layer the top half of the name was left showing,
    # too cut off for Tesseract and plain to a person).
    for box in _writing_boxes():
        writing = result.image.crop(box)
        assert writing.getcolors(1_000_000) == [(writing.width * writing.height, page_redaction.REDACTION_RGB)], box
    assert "label" in result.layers
    text = _read(result.image)
    assert "Priya" not in text and "Shah" not in text and "302918475" not in text.replace(" ", "")
    assert "plus" in text  # the question is still there


# -- which roster names are searched for --------------------------------------


@needs_tesseract
def test_a_page_fed_in_upside_down_is_painted_too() -> None:
    """A real scan had one sheet the wrong way round: its Name line at the
    bottom, upside down, where an upright read sees nothing."""
    page = _written_above_the_rule().rotate(180)

    result = redact_page(page)

    assert result.image is not None and "label" in result.layers
    width, height = page.size
    for x0, y0, x1, y1 in _writing_boxes():
        writing = result.image.crop((width - x1, height - y1, width - x0, height - y0))
        assert writing.getcolors(1_000_000) == [(writing.width * writing.height, page_redaction.REDACTION_RGB)]


@needs_tesseract
def test_identity_paint_boxes_is_what_redact_page_paints() -> None:
    page = _written_above_the_rule()

    found = page_redaction.identity_paint_boxes(page, long_number_digits=7)
    result = redact_page(page, long_number_digits=7)

    assert found.available and result.image is not None
    assert result.painted == len(found.boxes) and result.layers == found.layers
    assert all(0 <= v <= 1 for band in found.bands(page.size) for v in band)


# -- each page is read its own way up --------------------------------------------
# Reading every page upright and upside down painted printed questions: on a
# real scan "(10 pts)" read upside down came out as "(sid", a label.


def _questions_page():  # noqa: ANN202
    return _page(
        [
            (100, 150, "4. (25 pts) Answer both parts."),
            (140, 400, "a) (10 pts) What is 2 to the power of 5?"),
            (140, 800, "b) (15 pts) Convert binary 1010 to decimal."),
            (100, 1200, "5. (20 pts) In a few words, what is a variable?"),
            (100, 1600, "6. (20 pts) Write a Python expression for the last item."),
        ]
    )


@needs_tesseract
def test_printed_points_on_an_upright_page_are_not_painted() -> None:
    page = _questions_page()

    found = page_redaction.identity_paint_boxes(page)
    result = redact_page(page)

    assert found.orientation == 0 and found.orientation_by in ("osd", "reads")
    assert found.boxes == () and result.painted == 0
    assert result.image is not None and result.image.tobytes() == page.tobytes()


@needs_tesseract
def test_an_upside_down_labelled_page_is_decided_upside_down_and_painted() -> None:
    page = _written_above_the_rule().rotate(180)

    found = page_redaction.identity_paint_boxes(page)

    assert found.orientation == 180 and "label" in found.layers


@needs_tesseract
def test_a_given_orientation_is_honoured_end_to_end() -> None:
    page = _written_above_the_rule().rotate(180)

    result = redact_page(page, orientation=180)
    found = page_redaction.identity_paint_boxes(page, orientation=180)

    assert (found.orientation, found.orientation_by) == (180, "given")
    assert result.image is not None and "label" in result.layers
