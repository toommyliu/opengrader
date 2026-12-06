from opengrader.core.submissions.page_context import PageContextEntry
from opengrader.tui.page_render import render_page_context_png
from unit.tui.test_page_render import _identified_pdf, _row_is_redacted, needs_ocr


@needs_ocr
def test_identity_header_is_painted_out_for_anonymous_grading(tmp_path):
    dest = tmp_path / "page.png"
    entry = PageContextEntry(page_number=1, kind="response")
    outcome = render_page_context_png(
        _identified_pdf(tmp_path), entry, dest, redact_identity=True
    )
    assert outcome.ok is True
    assert outcome.redacted is True
    assert _row_is_redacted(dest, 150 / 792) is True
    assert _row_is_redacted(dest, 180 / 792) is True
    assert _row_is_redacted(dest, 600 / 792) is False


@needs_ocr
def test_redaction_never_covers_the_answer_being_graded(tmp_path):
    dest = tmp_path / "page.png"
    entry = PageContextEntry(
        page_number=1, kind="response", highlights=((0.0, 0.15, 1.0, 0.5),)
    )
    outcome = render_page_context_png(
        _identified_pdf(tmp_path), entry, dest, redact_identity=True
    )
    assert outcome.ok is True
    assert _row_is_redacted(dest, 0.30) is False
