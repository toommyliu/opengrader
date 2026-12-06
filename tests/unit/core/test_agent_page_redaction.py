"""Painting names, IDs and QR codes out of whole pages before an assistant sees them."""

from __future__ import annotations


import pytest

from opengrader.core.agent import page_redaction
from opengrader.core.agent.page_redaction import describe_check, redact_page
from opengrader.core.submissions.identity_redaction import RedactionPlan


ROSTER = [("Jane Smith", "123456789"), ("Carlos Rivera", "987654321")]


def _page(lines: list[tuple[int, int, str]], size: tuple[int, int] = (1700, 2200)):
    from PIL import Image, ImageDraw, ImageFont

    image = Image.new("RGB", size, "white")
    pen = ImageDraw.Draw(image)
    font = ImageFont.load_default(size=48)
    for x, y, text in lines:
        pen.text((x, y), text, fill="black", font=font)
    return image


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


# -- each page is read its own way up --------------------------------------------
# Reading every page upright and upside down painted printed questions: on a
# real scan "(10 pts)" read upside down came out as "(sid", a label.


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
