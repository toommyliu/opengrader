"""Painting names, IDs and QR codes out of whole pages before an assistant sees them."""

from __future__ import annotations

import io

import pytest

from opengrader.core.agent import page_redaction
from opengrader.core.agent.common import AgentError
from opengrader.core.agent.page_redaction import describe_check, redact_page, redact_pages
from opengrader.core.submissions.identity_redaction import RedactionPlan


def _tesseract_works() -> bool:
    try:
        page_redaction.require_tesseract()
        return True
    except AgentError:
        return False


needs_tesseract = pytest.mark.skipif(not _tesseract_works(), reason="Tesseract is not installed")

ROSTER = [("Jane Smith", "123456789"), ("Carlos Rivera", "987654321")]


def _page(lines: list[tuple[int, int, str]], size: tuple[int, int] = (1700, 2200)):
    from PIL import Image, ImageDraw, ImageFont

    image = Image.new("RGB", size, "white")
    pen = ImageDraw.Draw(image)
    font = ImageFont.load_default(size=48)
    for x, y, text in lines:
        pen.text((x, y), text, fill="black", font=font)
    return image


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


def test_an_error_in_a_layer_withholds_the_page(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(page_redaction, "plan_identity_redaction", lambda *_a, **_k: RedactionPlan())

    def broken(_page):
        raise RuntimeError("secret text Jane Smith")

    monkeypatch.setattr(page_redaction, "_qr_paint_boxes", broken)

    result = redact_page(_page([], size=(300, 400)))

    assert result.image is None
    assert result.withheld_reason == "the page could not be checked (RuntimeError)"
    assert "Jane" not in result.withheld_reason


def test_a_header_that_cannot_be_located_withholds_the_page(monkeypatch: pytest.MonkeyPatch) -> None:
    unavailable = RedactionPlan(available=False, reason="the identity header could not be located (OSError)")
    monkeypatch.setattr(page_redaction, "plan_identity_redaction", lambda *_a, **_k: unavailable)

    result = redact_page(_page([], size=(300, 400)))

    assert result.image is None and result.withheld_reason == unavailable.reason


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


def _word(text: str, x0: int, x1: int):
    return page_redaction._Word(text=text, box=(x0, 100, x1, 140), line=(6, 1, 1, 1))


def test_a_badly_read_half_of_a_name_beside_the_other_half_is_painted_too() -> None:
    line = [_word("so", 0, 40), _word("Sane", 60, 140), _word("Smith", 160, 260), _word("ends", 280, 360)]

    assert page_redaction._name_words(line, page_redaction._name_parts(ROSTER)) == {1, 2}


def test_three_letter_name_parts_match_exactly() -> None:
    names = page_redaction._name_parts([("Ann Lee", "")])
    line = [_word("and", 0, 60), _word("see", 80, 140), _word("Lee", 160, 220)]

    assert page_redaction._name_words(line, names) == {2}


def test_split_and_spread_numbers() -> None:
    together = [_word("1234", 0, 100), _word("5678", 130, 230)]
    apart = [_word("3", 0, 20), _word("5", 300, 320)]

    assert [len(g) for g in page_redaction._number_groups(together)] == [2]
    assert [len(g) for g in page_redaction._number_groups(apart)] == [1, 1]
    boxes = page_redaction._word_paint_boxes(together, [("", "12345678")], 9)
    assert {layer for layer, _box in boxes} == {"id"} and len(boxes) == 2


def test_long_number_length_follows_the_roster() -> None:
    assert page_redaction._long_number_length([]) == 7
    assert page_redaction._long_number_length([("A", "12345678"), ("B", "123456"), ("C", "12")]) == 6


def test_the_corner_square_matches_where_the_catalog_reads_codes() -> None:
    from opengrader.core.pages import catalog

    assert page_redaction._QR_CORNER == catalog._QR_CORNER


def test_describe_check_says_what_was_searched_for() -> None:
    assert describe_check(34) == (
        "Checked against the names and IDs of 34 students; "
        "labelled Name/ID fields, QR codes and long numbers were hidden as well."
    )
    assert describe_check(0).startswith("No roster: only labelled Name/ID fields")
    assert "exam" not in describe_check(1) + describe_check(0)


# -- writing above a printed label (a real scan did this) ----------------------


def _hand_font(size: int):  # noqa: ANN202
    from PIL import ImageFont

    for path in ("/System/Library/Fonts/Supplemental/Bradley Hand Bold.ttf", "/System/Library/Fonts/Noteworthy.ttc"):
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default(size=size)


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


def test_the_label_area_reaches_above_the_label_and_to_the_page_edge() -> None:
    words = [page_redaction._Word("Name", (340, 360, 394, 378), (11, 2, 1, 1))]

    [box] = page_redaction._label_paint_boxes(words, (1274, 1650))

    assert box[0] < 340 and box[1] <= 360 - 3 * 18 and box[2] == 1274 and box[3] >= 378 + 18


def test_a_label_word_inside_a_long_question_is_not_a_field() -> None:
    text = "Explain why a hash table name lookup is fast on average in practice".split()
    words = [page_redaction._Word(w, (i * 60, 100, i * 60 + 50, 120), (6, 1, 1, 1)) for i, w in enumerate(text)]

    assert page_redaction._label_paint_boxes(words, (1274, 1650)) == []


# -- which roster names are searched for --------------------------------------


def test_class_identities_reads_every_roster_file_even_two(tmp_path) -> None:  # noqa: ANN001
    from opengrader.core.submissions.roster_check import class_roster_paths

    (tmp_path / "roster.csv").write_text(
        "Last Name,First Name,SID,Email,Role,Section\n"
        "Bell,Marcus,583920146,marcus.bell@example.edu,Student,02\n"
        "Cole,Dana,840275163,dana.cole@example.edu,Student,02\n",
        encoding="utf-8",
    )
    (tmp_path / "roster.tsv").write_text("302918475\tPriya Shah\n583920146\tMarcus Bell\n", encoding="utf-8")
    (tmp_path / "notes.txt").write_text("bring pencils\n", encoding="utf-8")
    assert class_roster_paths(tmp_path) == ()  # ambiguous for the pipeline

    found = page_redaction.class_identities(tmp_path)

    assert sorted(found) == [("Dana Cole", "840275163"), ("Marcus Bell", "583920146"), ("Priya Shah", "302918475")]
    assert page_redaction.class_identities(tmp_path / "missing") == []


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


@pytest.mark.parametrize("angle", [0, 90, 180, 270])
def test_boxes_read_on_a_turned_page_land_where_they_were(angle: int) -> None:
    from PIL import Image

    page = Image.new("L", (300, 200), 0)
    page.paste(255, (10, 20, 40, 30))
    turned = page_redaction._turn(page, angle)

    assert page_redaction._unturn(turned.getbbox(), angle, page.size) == (10, 20, 40, 30)


def test_paint_is_cut_away_from_a_protected_answer() -> None:
    clip = page_redaction._clip_to_protect
    answer = [(100, 300, 900, 500)]

    assert clip((0, 100, 1000, 350), answer) == (0, 100, 1000, 300)  # reaches into it from above
    assert clip((0, 450, 1000, 700), answer) == (0, 500, 1000, 700)  # from below
    assert clip((150, 320, 400, 480), answer) is None  # wholly inside
    assert clip((950, 320, 1200, 480), answer) == (950, 320, 1200, 480)  # beside it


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


def test_a_label_glued_to_other_marks_counts_only_upright() -> None:
    def line(*texts: str):  # noqa: ANN202
        return [page_redaction._Word(t, (100 + 80 * i, 500, 160 + 80 * i, 530), (11, 1, 1, 1)) for i, t in enumerate(texts)]

    size = (1274, 1650)
    assert page_redaction._label_paint_boxes(line("(sid"), size)  # the upright rule: as before
    assert page_redaction._label_paint_boxes(line("(sid"), size, strict=True) == []
    assert page_redaction._label_paint_boxes(line("1O", "SID"), size, strict=True) != []
    assert page_redaction._label_paint_boxes(line("Name:"), size, strict=True) != []


def _counting_reads(monkeypatch: pytest.MonkeyPatch, words_by_angle=None) -> list[int]:  # noqa: ANN001
    """Stub the reads: records the angle of each, from the turned image's size
    and an index painted into it (no Tesseract)."""
    seen: list[int] = []

    def fake_read(image):  # noqa: ANN001, ANN202
        angle = image.info.get("angle", 0)
        seen.append(angle)
        return list((words_by_angle or {}).get(angle, []))

    def fake_turn(page, angle):  # noqa: ANN001, ANN202
        turned = page.copy() if angle == 0 else page.rotate(angle, expand=True)
        turned.info["angle"] = angle
        return turned

    monkeypatch.setattr(page_redaction, "_read_words", fake_read)
    monkeypatch.setattr(page_redaction, "_turn", fake_turn)
    return seen


def test_a_page_whose_way_up_cannot_be_told_is_read_every_way(monkeypatch: pytest.MonkeyPatch) -> None:
    seen = _counting_reads(monkeypatch)  # no words either way
    monkeypatch.setattr(page_redaction, "_osd_angle", lambda _page: None)

    reads, decided, how = page_redaction._page_reads(_page([], size=(300, 400)), None)

    assert sorted(seen) == [0, 180] and sorted(reads) == [0, 180]
    assert decided is None and how == "unclear"
    landscape = page_redaction._page_reads(_page([], size=(400, 300)), None)
    assert sorted(landscape[0]) == [0, 90, 180, 270]


def test_a_clear_winner_among_reads_decides(monkeypatch: pytest.MonkeyPatch) -> None:
    word = lambda text, conf: page_redaction._Word(text, (0, 0, 10, 10), (6, 1, 1, 1), conf)  # noqa: E731
    upright = [word(w, 90) for w in "Convert binary into decimal Write expression".split()]
    garbage = [word("SI", 40), word("pqs", 30)]
    _counting_reads(monkeypatch, {0: garbage, 180: upright})
    monkeypatch.setattr(page_redaction, "_osd_angle", lambda _page: None)

    reads, decided, how = page_redaction._page_reads(_page([], size=(300, 400)), None)

    assert decided == 180 and how == "reads" and list(reads) == [180]


def test_a_given_orientation_is_read_alone_without_asking_tesseract(monkeypatch: pytest.MonkeyPatch) -> None:
    seen = _counting_reads(monkeypatch)

    def no_osd(_page):  # noqa: ANN001, ANN202
        raise AssertionError("the orientation check must not run when the way up is given")

    monkeypatch.setattr(page_redaction, "_osd_angle", no_osd)

    reads, decided, how = page_redaction._page_reads(_page([], size=(300, 400)), 180)

    assert seen == [180] and list(reads) == [180] and (decided, how) == (180, "given")
    with pytest.raises(ValueError):
        page_redaction._page_reads(_page([], size=(300, 400)), 45)


@needs_tesseract
def test_a_given_orientation_is_honoured_end_to_end() -> None:
    page = _written_above_the_rule().rotate(180)

    result = redact_page(page, orientation=180)
    found = page_redaction.identity_paint_boxes(page, orientation=180)

    assert (found.orientation, found.orientation_by) == (180, "given")
    assert result.image is not None and "label" in result.layers
