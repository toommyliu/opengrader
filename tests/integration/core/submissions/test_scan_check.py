from pathlib import Path

import fitz
import pytest
from PIL import Image

from opengrader.core.submissions.scan_check import (
    OrientationUnavailableError,
    ScanIssueKind,
    analyze_scan_pdf,
    apply_rotation_fixes,
    detect_page_orientation,
)
from unit.core.submissions.test_scan_check import _kinds, _pdf


def test_analyze_folds_in_the_page_count_expectation(tmp_path: Path) -> None:
    report = analyze_scan_pdf(
        _pdf(tmp_path / "scan.pdf", pages=5),
        pages_per_submission=2,
        check_orientation=False,
    )
    assert ScanIssueKind.PAGE_COUNT_MISMATCH in _kinds(report.issues)


def _osd_available() -> bool:
    try:
        detect_page_orientation(Image.new("L", (100, 100), color=255))
    except OrientationUnavailableError:
        return False
    except Exception:
        return True
    return True


needs_osd = pytest.mark.skipif(
    not _osd_available(), reason="requires Tesseract with osd.traineddata"
)


def _text_pdf(path: Path, *, rotation: int) -> Path:
    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    body = ("The quick brown fox jumps over the lazy dog. " * 3 + "\n") * 12
    page.insert_textbox(fitz.Rect(60, 80, 552, 700), body, fontsize=12)
    page.set_rotation(rotation)
    doc.save(str(path))
    doc.close()
    return path


@needs_osd
@pytest.mark.parametrize("rotation", [90, 180, 270])
def test_the_reported_rotation_really_makes_the_page_upright(
    tmp_path: Path, rotation: int
) -> None:
    source = _text_pdf(tmp_path / f"rot{rotation}.pdf", rotation=rotation)

    report = analyze_scan_pdf(source)
    assert report.rotation_plan.angles, "a turned page should have been detected"

    upright = tmp_path / f"rot{rotation}-upright.pdf"
    apply_rotation_fixes(source, upright, report.rotation_plan)

    assert analyze_scan_pdf(upright).rotation_plan.angles == {}


@needs_osd
def test_an_upright_page_is_left_alone(tmp_path: Path) -> None:
    report = analyze_scan_pdf(_text_pdf(tmp_path / "fine.pdf", rotation=0))
    assert report.orientation_available is True
    assert report.rotation_plan.angles == {}
    assert ScanIssueKind.ROTATED_PAGE not in _kinds(report.issues)


def test_the_same_scan_is_checked_once_per_process(tmp_path: Path, monkeypatch) -> None:
    # A pipeline run checked every page in scan-check, then again in the
    # splitter's pre-flight (2026-11-05: 12 pages rendered and OCR'd twice).
    from opengrader.core import pdf_utils

    renders = []
    real_render = pdf_utils.render_page_to_image
    monkeypatch.setattr(
        pdf_utils,
        "render_page_to_image",
        lambda *a, **k: renders.append(1) or real_render(*a, **k),
    )
    scan = _pdf(tmp_path / "scan.pdf", pages=3)
    messages: list[str] = []

    first = analyze_scan_pdf(scan, check_orientation=False, pages_per_submission=3)
    second = analyze_scan_pdf(
        scan,
        check_orientation=False,
        pages_per_submission=3,
        progress_callback=messages.append,
    )

    assert second is first
    assert len(renders) == 3
    assert messages == ["Scan already checked in this run (3 pages)"]


def test_a_scan_is_checked_again_when_its_bytes_or_settings_change(tmp_path: Path) -> None:
    scan = _pdf(tmp_path / "scan.pdf", pages=2)
    first = analyze_scan_pdf(scan, check_orientation=False)

    other_settings = analyze_scan_pdf(scan, check_orientation=False, pages_per_submission=2)
    _pdf(scan, pages=3)  # replaced in place, same name
    replaced = analyze_scan_pdf(scan, check_orientation=False)

    assert other_settings is not first
    assert replaced.page_count == 3
