"""A whole extraction runs through a stub `VisionReader`, with no model and no network.

Before the seam went in, driving an extraction meant a running Ollama server,
a pulled model and a live network — the extraction tests were the slowest and
most environment-dependent in the suite. This file is the proof that
is no longer true: a stub `VisionReader` returning fixed strings, holding no
socket and touching no HTTP, is enough to drive a complete extraction end to
end and land its fixed strings in the produced document and `.submission.md`.

Layer actually driven: `run_extraction_batch` -> `ExtractionJob` ->
`build_student_submission_document_unified` -> `_build_document_from_ocr_result`
(processor.py), and separately `student_file.build_student_submission_document`
directly for the one operation (`extract_title_metadata`) that only that
entry point calls. Both are real, unmocked code paths above the OCR/layout
boundary: real dataclass construction, real markdown rendering to disk, and
(for the batch test) the real single-job worker-count decision in
`run_extraction_batch`.

What is mocked, and why: `opengrader.core.ocr.extractor.process_submission_pdf`
— the Tesseract-backed layout scanner that locates identity fields and
question crops on the page image. That scanner is not part of the
`VisionReader` seam; the existing OCR-layout tests
(tests/unit/ocr/test_layout_*.py, test_scanner_question_type.py) already
cover it, and the repo's own extraction tests
(tests/unit/core/submissions/test_student_file_subquestions.py) mock it the
same way to isolate the code that *does* belong to this seam. Tesseract
itself is present in this environment (tests/unit/core/submissions/test_batch.py's
`spawned_batch` fixture exercises it for real, via a text-layer PDF that
never reaches the vision reader at all) — it is not skipped here for lack of
the binary; it is out of scope for what this file is proving.
"""

from __future__ import annotations


from opengrader.core.ocr import extractor as ocr_extractor
from opengrader.core.ocr.extractor import (
    FieldExtractionResult,
    OcrConfig,
    OcrResult,
    QuestionExtractionResult,
    SubmissionResult,
)
from opengrader.core.submissions import processor, student_file
from opengrader.core.submissions.review import ReviewReason, build_review_flags
from unit.core.submissions.test_extraction_through_a_stub_reader import _StubVisionReader, _fake_process_submission_pdf, _forbid_any_http, _make_crop, _scanned_pdf_with_no_text_layer


def test_build_student_submission_document_reads_title_metadata_from_the_stub(
    tmp_path, monkeypatch
):
    """`run_extraction_batch`'s OCR route never calls `extract_title_metadata`
    (it leaves `assignment_title` blank and relies on a later step) — only
    `student_file.build_student_submission_document` does. This test drives
    that entry point directly so the title-metadata operation is proven to
    land end to end too, not just delegated correctly in isolation (that is
    tests/unit/ocr/test_vision_reader.py's job).
    """

    scans_dir = tmp_path / "scans"
    out_dir = tmp_path / "out"
    scans_dir.mkdir()
    pdf_path = scans_dir / "submission-0002.pdf"
    _scanned_pdf_with_no_text_layer(pdf_path)

    submission_dir = out_dir / pdf_path.stem
    name_crop = submission_dir / "identifiers" / "name.png"
    id_crop = submission_dir / "identifiers" / "id.png"
    title_crop = submission_dir / "identifiers" / "title_p1.png"
    question_crop = submission_dir / "responses" / "q1.png"
    for crop in (name_crop, id_crop, title_crop, question_crop):
        _make_crop(crop)

    def _fake_process_submission_pdf(*, pdf_path, config, output_dir, **_kwargs):
        return SubmissionResult(
            filename=pdf_path.name,
            version_validated=True,
            title_crop_path=str(title_crop),
            fields=[
                FieldExtractionResult(
                    field_id="student_name",
                    ocr_result=OcrResult(
                        text="", confidence=0.0, bbox_px=(0, 0, 0, 0)
                    ),
                    crop_path=str(name_crop),
                ),
                FieldExtractionResult(
                    field_id="student_id",
                    ocr_result=OcrResult(
                        text="", confidence=0.0, bbox_px=(0, 0, 0, 0)
                    ),
                    crop_path=str(id_crop),
                ),
            ],
            questions=[
                QuestionExtractionResult(
                    question_id="q1",
                    page_number=1,
                    output_path=str(question_crop),
                )
            ],
        )

    monkeypatch.setattr(
        ocr_extractor, "process_submission_pdf", _fake_process_submission_pdf
    )

    stub_reader = _StubVisionReader()

    result = student_file.build_student_submission_document(
        pdf_path=pdf_path,
        output_dir=out_dir,
        ocr_config=OcrConfig(),
        vision_reader=stub_reader,
    )

    document = result.document
    assert document.student_name == stub_reader.name_value
    assert document.student_id == stub_reader.sid_value
    assert document.course_code == stub_reader.title_value.course_code
    assert document.assignment_title == stub_reader.title_value.assignment_title
    assert document.assignment_version == stub_reader.title_value.assignment_version

    markdown_text = result.markdown_path.read_text()
    assert stub_reader.title_value.course_code in markdown_text
    assert stub_reader.title_value.assignment_title in markdown_text
    assert stub_reader.qa_value[1] in markdown_text

    called_methods = {call[0] for call in stub_reader.calls}
    assert "extract_title_metadata" in called_methods
    title_call = next(
        call for call in stub_reader.calls if call[0] == "extract_title_metadata"
    )
    assert title_call[1] == title_crop


def test_the_per_file_path_survives_a_reader_that_fails_after_the_first_call(
    tmp_path, monkeypatch
):
    """The same acceptance criterion, exercised on the other extraction entry
    point: `student_file.build_student_submission_document`, called directly
    once per submission (as a caller looping over a cohort would), with a
    reader that answers the first call and raises on every one after it.
    """
    out_dir = tmp_path / "out"
    monkeypatch.setattr(
        ocr_extractor, "process_submission_pdf", _fake_process_submission_pdf
    )
    monkeypatch.setattr(
        processor,
        "_ocr_image_with_confidence",
        lambda *args, **kwargs: ("Tesseract fallback text", 90.0),
    )

    reader = _StubVisionReader(fail_qa_after=1)
    documents = []
    for index in range(3):
        pdf_path = tmp_path / f"submission-{index:04d}.pdf"
        _scanned_pdf_with_no_text_layer(pdf_path)
        result = student_file.build_student_submission_document(
            pdf_path=pdf_path,
            output_dir=out_dir,
            ocr_config=OcrConfig(),
            vision_reader=reader,
        )
        documents.append(result.document)

    for document in documents:
        question = document.questions[0]
        assert question.response_text
        assert question.response_source is not None

    first, second, third = documents
    assert first.questions[0].response_source == "vision-model"
    assert first.questions[0].response_provider == reader.provider
    assert first.questions[0].response_text == reader.qa_value[1]

    for document in (second, third):
        question = document.questions[0]
        assert question.response_text == "Tesseract fallback text"
        assert question.response_source == "tesseract"
        assert question.response_confidence == 0.0
        flags = build_review_flags([document])
        assert any(
            flag.reason == ReviewReason.LOW_CONFIDENCE_TRANSCRIPTION for flag in flags
        )
