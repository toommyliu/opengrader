from pathlib import Path  # noqa: E402

from opengrader.core.submissions.reorder import (  # noqa: E402
    PageNumberLayoutInfo,
    reorder_pdf_pages,
)
from unit.core.submissions.test_reorder import _scan_with_footers


def _template(total_pages: int) -> PageNumberLayoutInfo:
    return PageNumberLayoutInfo(
        bbox_norm=(0.4, 0.95, 0.2, 0.04),
        page_w=612,
        page_h=792,
        total_pages=total_pages,
        page_labels=tuple(range(1, total_pages + 1)),
    )


def test_reorder_reports_the_extra_page_it_moved_to_the_end(tmp_path: Path) -> None:
    pdf = _scan_with_footers(tmp_path / "s.pdf", ["1", None, "2", "3"])
    result = reorder_pdf_pages(
        pdf, blank_template_layout=_template(3), extra_work_pages=True
    )
    assert result.changed is True
    assert result.extra_work_pages == (4,)


def test_reorder_reports_extra_pages_even_when_nothing_moved(tmp_path: Path) -> None:
    pdf = _scan_with_footers(tmp_path / "s.pdf", ["1", "2", "3", None])
    result = reorder_pdf_pages(
        pdf, blank_template_layout=_template(3), extra_work_pages=True
    )
    assert result.changed is False
    assert result.extra_work_pages == (4,)


def test_reorder_reports_nothing_without_the_flag(tmp_path: Path) -> None:
    pdf = _scan_with_footers(tmp_path / "s.pdf", ["1", "2", "3", None])
    result = reorder_pdf_pages(pdf, blank_template_layout=_template(4))
    assert result.extra_work_pages == ()
