"""Intake boundaries: lossless plans, durable publication, and safe retries."""


from pypdf import PdfReader

from opengrader.core.submissions.scan_plan import ScanPage, validate_scan_plan, write_scan_submission
from integration.server.test_scans import pdf_bytes, source


def test_materialized_plan_preserves_source_and_page_ownership(tmp_path):
    source = tmp_path / "source.pdf"
    original = pdf_bytes()
    source.write_bytes(original)
    groups = [[ScanPage(3, 90), ScanPage(1)], [ScanPage(4)]]
    validate_scan_plan(4, groups, [2])
    output = tmp_path / "submission.pdf"
    write_scan_submission(source, output, groups[0])
    pages = PdfReader(output).pages
    assert "Source page 3" in pages[0].extract_text()
    assert pages[0].rotation == 90
    assert "Source page 1" in pages[1].extract_text()
    assert source.read_bytes() == original
