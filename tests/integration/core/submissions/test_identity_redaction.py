import pytest
from PIL import Image, ImageDraw

from opengrader.core.submissions.identity_redaction import (
    DEFAULT_TOP_FRACTION,
    plan_identity_redaction,
)


def _page(*, header: str | None, ink: bool = True) -> Image.Image:
    image = Image.new("RGB", (1275, 1650), "white")
    draw = ImageDraw.Draw(image)
    if header is not None:
        draw.text((80, 300), header, fill="black")
    if ink:
        draw.text((80, 1000), "the derivation continues on the back", fill="black")
    return image


def _ocr_available() -> bool:
    try:
        import pytesseract

        pytesseract.get_tesseract_version()
    except Exception:
        return False
    return True


needs_ocr = pytest.mark.skipif(
    not _ocr_available(), reason="requires a Tesseract binary"
)


@needs_ocr
def test_a_named_header_is_redacted():
    plan = plan_identity_redaction(_page(header="Name: Ann Lee"))
    assert plan.available is True
    assert plan.bands, "the Name line should have produced a band"
    x, y, width, height = plan.bands[0]
    assert (x, width) == (0.0, 1.0)
    assert y < 300 / 1650 < y + height


@needs_ocr
def test_a_page_with_no_header_is_not_redacted():
    plan = plan_identity_redaction(_page(header=None))
    assert plan.available is True
    assert plan.bands == ()


@needs_ocr
def test_a_blank_page_is_not_redacted():
    plan = plan_identity_redaction(Image.new("RGB", (600, 800), "white"))
    assert plan.available is True
    assert plan.bands == ()


@needs_ocr
def test_an_unreadable_inked_header_hides_the_whole_search_strip():
    image = Image.new("RGB", (600, 800), "white")
    ImageDraw.Draw(image).rectangle([20, 40, 580, 120], fill=(30, 30, 30))
    plan = plan_identity_redaction(image)
    assert plan.available is True
    (band,) = plan.bands
    assert band[1] == 0.0
    assert band[3] == pytest.approx(int(800 * DEFAULT_TOP_FRACTION) / 800)
    assert "too faint" in plan.reason


@needs_ocr
def test_an_unreadable_pencil_header_still_fails_closed():
    image = Image.new("RGB", (600, 800), "white")
    ImageDraw.Draw(image).rectangle([20, 40, 580, 90], fill=(165, 165, 165))

    plan = plan_identity_redaction(image)

    assert plan.available is True
    assert plan.bands, "a faint header must still be hidden, not treated as blank"
    assert "too faint" in plan.reason


@needs_ocr
def test_genuinely_blank_paper_still_hides_nothing():
    import numpy as np

    grain = np.clip(
        np.random.default_rng(0).normal(242, 8, (800, 600, 3)), 0, 255
    ).astype("uint8")
    plan = plan_identity_redaction(Image.fromarray(grain, "RGB"))

    assert plan.available is True
    assert plan.bands == ()
