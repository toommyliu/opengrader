"""GuardedVisionReader paints answer crops before a cloud host sees them.

The fake cloud reader records the BYTES of the file it was handed (and the
path), so a test can tell a painted copy from the caller's original. The
painting itself is `core/agent/page_redaction.redact_crop`; the logic tests
stand in for it, and two tests run the real thing on a drawn crop when
Tesseract is installed.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from opengrader.core import egress
from unit.ocr.test_cloud_crop_painting import ROSTER, _BytesRecorder, _guard, _lines


needs_tesseract = pytest.mark.skipif(
    shutil.which("tesseract") is None, reason="Tesseract is not installed"
)


def _crop(path: Path, lines: list[str], *, size: int = 36) -> Path:
    from PIL import Image, ImageDraw, ImageFont

    font = ImageFont.load_default(size=size)
    image = Image.new("RGB", (1100, 90 * len(lines) + 40), "white")
    draw = ImageDraw.Draw(image)
    for index, text in enumerate(lines):
        draw.text((30, 30 + 90 * index), text, fill="black", font=font)
    image.save(path)
    return path


# -- the cloud gets a painted copy -------------------------------------------


# -- a crop that cannot be cleared stays on this machine ------------------------


# -- local providers and the kill switch -----------------------------------------


# -- the log and the summary ----------------------------------------------------


# -- the real painter, on a drawn crop --------------------------------------------


def _ocr(data: bytes) -> str:
    import io

    import pytesseract
    from PIL import Image

    return pytesseract.image_to_string(Image.open(io.BytesIO(data)))


@needs_tesseract
def test_a_signed_crop_reaches_the_cloud_without_the_name_or_id(tmp_path) -> None:
    crop = _crop(
        tmp_path / "q1.png",
        ["The answer is 42 because of the rule.", "", "", "Grace Hopper 123456789"],
    )
    before = crop.read_bytes()
    inner = _BytesRecorder()

    with egress.recording(tmp_path) as log:
        _guard(inner, classmates=ROSTER).extract_handwriting_only(image_path=crop)

    ((sent_path, sent_bytes),) = inner.sent
    assert sent_path != crop and crop.read_bytes() == before
    seen = _ocr(sent_bytes)
    assert "Hopper" not in seen and "123456789" not in seen
    assert "42" in seen  # the answer still reads
    assert _lines(log)[0]["redaction"] == "painted"


@needs_tesseract
def test_a_labelled_name_is_painted_even_without_a_roster(tmp_path) -> None:
    crop = _crop(
        tmp_path / "q1.png",
        ["Name: Grace Hopper", "", "", "", "The answer is 42 because of the rule."],
    )
    inner = _BytesRecorder()
    with egress.recording(tmp_path):
        _guard(inner).extract_handwriting_only(image_path=crop)
    ((_path, sent_bytes),) = inner.sent
    seen = _ocr(sent_bytes)
    assert "Hopper" not in seen and "42" in seen


# -- who the crops belong to: the plumbing ------------------------------------------
