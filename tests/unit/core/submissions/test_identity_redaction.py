import pytest
from PIL import Image

from opengrader.core.submissions.identity_redaction import (
    RedactionPlan,
    TextLine,
    bands_from_lines,
    clip_bands,
    line_is_identity_field,
    plan_identity_redaction,
)


@pytest.mark.parametrize(
    "text",
    [
        "Name: ________________",
        "Name",
        "Student ID",
        "Student ID: 012345678",
        "Student Number ______",
        "SID",
        "Printed Name",
        "Last Name    First Name",
        "Signature: ____",
        "E-mail: ann@example.edu",
        "ID #",
    ],
)
def test_header_fields_are_redacted(text):
    assert line_is_identity_field(text) is True


@pytest.mark.parametrize(
    "text",
    [
        "Name three properties of a binary heap and justify each one",
        "Rename the variable and explain why the compiler rejected it",
        "CMPE 195 Midterm Exam",
        "Answer every question in the box provided",
        "",
        "   ",
    ],
)
def test_prompts_are_left_alone(text):
    assert line_is_identity_field(text) is False


def test_a_long_line_with_a_colon_is_still_treated_as_a_field():
    assert line_is_identity_field(
        "Student Name: ____________________ please print clearly in block capitals"
    ) is True


def test_bands_span_the_full_width_and_pad_the_line():
    lines = [TextLine(text="Name: ______", top=100, bottom=120)]
    (band,) = bands_from_lines(lines, page_height=1000)
    x, y, width, height = band
    assert (x, width) == (0.0, 1.0)
    assert y == pytest.approx((100 - 20 * 0.7) / 1000)
    assert y + height == pytest.approx((120 + 20 * 1.2) / 1000)


def test_adjacent_fields_merge_into_one_band():
    lines = [
        TextLine(text="Name: ______", top=100, bottom=130),
        TextLine(text="Student ID: ______", top=150, bottom=180),
    ]
    assert len(bands_from_lines(lines, page_height=1000)) == 1


def test_separated_fields_stay_separate_bands():
    lines = [
        TextLine(text="Name: ______", top=100, bottom=120),
        TextLine(text="Signature: ______", top=600, bottom=620),
    ]
    assert len(bands_from_lines(lines, page_height=1000)) == 2


def test_bands_are_clamped_to_the_page():
    lines = [TextLine(text="Name: ______", top=2, bottom=20)]
    (band,) = bands_from_lines(lines, page_height=1000)
    assert band[1] == 0.0


def test_no_identity_line_means_no_bands():
    lines = [TextLine(text="CMPE 195 Midterm", top=100, bottom=120)]
    assert bands_from_lines(lines, page_height=1000) == ()


def test_unknown_page_height_yields_nothing():
    assert bands_from_lines([TextLine("Name:", 0, 10)], page_height=0) == ()


def test_a_band_is_cut_off_above_the_answer_region():
    band = (0.0, 0.10, 1.0, 0.30)
    (clipped,) = clip_bands([band], protect=[(0.1, 0.25, 0.8, 0.4)])
    assert clipped == (0.0, 0.10, 1.0, pytest.approx(0.15))


def test_a_band_starting_inside_the_answer_region_is_dropped():
    assert clip_bands([(0.0, 0.30, 1.0, 0.10)], protect=[(0.1, 0.25, 0.8, 0.4)]) == ()


def test_a_band_clear_of_the_answer_survives_untouched():
    band = (0.0, 0.02, 1.0, 0.10)
    assert clip_bands([band], protect=[(0.1, 0.50, 0.8, 0.2)]) == (band,)


def test_no_protected_region_leaves_bands_alone():
    band = (0.0, 0.02, 1.0, 0.10)
    assert clip_bands([band], protect=[]) == (band,)


def test_ocr_failure_is_reported_as_unavailable(monkeypatch):
    import pytesseract

    def boom(*args, **kwargs):
        raise pytesseract.TesseractNotFoundError()

    monkeypatch.setattr(pytesseract, "image_to_data", boom)
    plan = plan_identity_redaction(Image.new("RGB", (600, 800), "white"))
    assert plan.available is False
    assert plan.bands == ()
    assert "could not be located" in plan.reason


def test_an_unmeasurable_image_is_unavailable():
    class NoSize:
        size = (0, 0)

    plan = plan_identity_redaction(NoSize())
    assert plan == RedactionPlan(
        bands=(), available=False, reason="the page could not be measured"
    )
