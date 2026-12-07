from pathlib import Path


from opengrader.core.ocr import extractor
from opengrader.core.ocr.extractor import (
    OcrConfig,
    process_submission_pdf,
)
from opengrader.core.ocr.layout import (
    DetectedQuestionRegion,
    SubmissionLayout,
)
from unit.ocr.test_extractor_multipart import _create_blank_pdf


def test_save_layout_debug_receives_final_question_bboxes_for_continuations(
    tmp_path: Path,
) -> None:
    pdf_path = tmp_path / "submission.pdf"
    _create_blank_pdf(pdf_path, page_count=2)

    def _fake_scan_layout(*_args: object, **_kwargs: object) -> SubmissionLayout:
        return SubmissionLayout(
            title_region=None,
            fields=[],
            review_reasons=[],
            questions=[
                DetectedQuestionRegion(
                    question_id="q1",
                    page_number=1,
                    question_number=1,
                    crop_bbox_norm=[0.1, 0.82, 0.8, 0.16],
                    continuation_segments=[(2, [0.1, 0.04, 0.8, 0.18])],
                    confidence=95.0,
                ),
            ],
        )

    captured: dict[int, list[tuple[str, tuple[int, int, int, int]]]] = {}

    def _fake_write_layout_debug(
        _layout: SubmissionLayout,
        _rendered_pages: dict[int, tuple[object, int, int]],
        _output_dir: Path,
        *,
        question_crop_bboxes_by_page: dict[
            int, list[tuple[str, tuple[int, int, int, int]]]
        ]
        | None = None,
    ) -> None:
        assert question_crop_bboxes_by_page is not None
        captured.update(question_crop_bboxes_by_page)

    original_scan_layout = extractor.scan_submission_layout
    original_write_layout_debug = extractor.write_layout_debug
    try:
        extractor.scan_submission_layout = _fake_scan_layout
        extractor.write_layout_debug = _fake_write_layout_debug
        process_submission_pdf(
            pdf_path=pdf_path,
            config=OcrConfig(),
            output_dir=tmp_path,
            response_format="png",
            dpi=72,
            save_layout_debug=True,
        )
    finally:
        extractor.scan_submission_layout = original_scan_layout
        extractor.write_layout_debug = original_write_layout_debug

    assert set(captured) == {1, 2}
    assert [question_id for question_id, _bbox in captured[1]] == ["q1"]
    assert [question_id for question_id, _bbox in captured[2]] == ["q1"]


def test_photographed_continuation_survives_stitching(tmp_path):
    import numpy as np
    import fitz
    from PIL import Image
    from pathlib import Path
    from opengrader.core.ocr.extractor import OcrConfig, process_submission_pdf
    from opengrader.core.pdf_utils import render_page_to_image

    source = Path(__file__).resolve().parents[3] / 'samples/cmpe142-midterm2/split-submissions/submission-0002.pdf'
    result = process_submission_pdf(source, OcrConfig(), tmp_path, dpi=200)
    question = next(question for question in result.questions if question.question_id == 'q4')
    assert [segment.page_number for segment in question.source_segments] == [1, 2]
    with fitz.open(source) as doc:
        page, width, height = render_page_to_image(doc, 1, dpi=200)
    x, y, w, h = question.source_segments[1].bbox_norm
    continuation = np.asarray(page.convert('RGB'))[round(y*height):round((y+h)*height), round(x*width):round((x+w)*width)]
    stitched = np.asarray(Image.open(question.output_path).convert('RGB'))
    # The student wrote on the second page; those exact pixels must remain visible.
    left = (stitched.shape[1] - continuation.shape[1]) // 2
    assert np.array_equal(stitched[-continuation.shape[0]:, left:left + continuation.shape[1]], continuation)
