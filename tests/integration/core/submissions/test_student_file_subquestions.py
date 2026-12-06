from pathlib import Path

from PIL import Image

from opengrader.core.ocr import extractor as ocr_extractor
from opengrader.core.ocr import ollama_vlm as ocr_ollama_vlm
from opengrader.core.ocr.extractor import (
    FieldExtractionResult,
    OcrConfig,
    OcrResult,
    QuestionExtractionResult,
    SubmissionResult,
)
from opengrader.core.ocr.ollama_vlm import OllamaVisionConfig, TitleMetadataResult
from opengrader.core.ocr.vision_reader import OllamaVisionReader
from opengrader.core.question_types import FREE_RESPONSE, MULTIPLE_CHOICE
from opengrader.core.submissions import student_file


def test_build_student_submission_document_respects_split_subquestions_flag(
    tmp_path: Path,
) -> None:
    output_dir = tmp_path / "out"
    submission_dir = output_dir / "student-0001"
    response_dir = submission_dir / "responses"
    response_dir.mkdir(parents=True, exist_ok=True)

    q1 = response_dir / "q1.png"
    q1a = response_dir / "q1a.png"
    q1b = response_dir / "q1b.png"

    Image.new("RGB", (200, 120), color=(255, 255, 255)).save(q1)
    Image.new("RGB", (200, 90), color=(255, 255, 255)).save(q1a)
    Image.new("RGB", (200, 90), color=(255, 255, 255)).save(q1b)

    def _fake_process_submission_pdf(
        *_args: object, **_kwargs: object
    ) -> SubmissionResult:
        return SubmissionResult(
            filename="student-0001.pdf",
            version_validated=True,
            fields=[
                FieldExtractionResult(
                    field_id="student_name",
                    ocr_result=OcrResult(
                        text="Jane Student", confidence=99.0, bbox_px=(0, 0, 0, 0)
                    ),
                    validated=True,
                ),
                FieldExtractionResult(
                    field_id="student_id",
                    ocr_result=OcrResult(
                        text="123456789", confidence=99.0, bbox_px=(0, 0, 0, 0)
                    ),
                    validated=True,
                ),
            ],
            questions=[
                QuestionExtractionResult(
                    question_id="q1",
                    page_number=1,
                    question_type=MULTIPLE_CHOICE,
                    output_path=str(q1),
                )
            ],
        )

    split_call_count = {"count": 0}

    def _fake_split_question_response_image(
        *,
        question_id: str,
        image_path: Path,
    ) -> list[student_file._SplitQuestionImage]:
        split_call_count["count"] += 1
        assert question_id == "q1"
        assert image_path == q1
        return [
            student_file._SplitQuestionImage("q1a", q1a, (0.0, 0.0, 1.0, 0.5)),
            student_file._SplitQuestionImage("q1b", q1b, (0.0, 0.5, 1.0, 0.5)),
        ]

    def _fake_classify_question_image_path(image_path: Path) -> str:
        if image_path == q1a:
            return MULTIPLE_CHOICE
        return FREE_RESPONSE

    original_process = ocr_extractor.process_submission_pdf
    original_split = student_file._split_question_response_image
    original_classify = student_file._classify_question_image_path
    try:
        ocr_extractor.process_submission_pdf = _fake_process_submission_pdf
        student_file._split_question_response_image = (
            _fake_split_question_response_image
        )
        student_file._classify_question_image_path = _fake_classify_question_image_path

        split_result = student_file.build_student_submission_document(
            pdf_path=tmp_path / "student-0001.pdf",
            output_dir=output_dir,
            ocr_config=OcrConfig(),
            split_subquestions=True,
            skip_ollama_qa=True,
        )

        assert [q.question_id for q in split_result.document.questions] == [
            "q1a",
            "q1b",
        ]
        assert [q.question_type for q in split_result.document.questions] == [
            MULTIPLE_CHOICE,
            FREE_RESPONSE,
        ]
        assert split_result.document.source_pdf == "../../student-0001.pdf"
        assert split_result.markdown_path.parent.name == "student-0001"
        assert split_result.responses_dir == (
            split_result.markdown_path.parent / "responses"
        )
        assert (
            split_result.document.questions[0].response_image_path
            == "responses/q1a.png"
        )
        assert split_call_count["count"] == 1

        split_call_count["count"] = 0
        no_split_result = student_file.build_student_submission_document(
            pdf_path=tmp_path / "student-0001.pdf",
            output_dir=output_dir,
            ocr_config=OcrConfig(),
            split_subquestions=False,
            skip_ollama_qa=True,
        )

        assert [q.question_id for q in no_split_result.document.questions] == ["q1"]
        assert no_split_result.document.questions[0].question_type == MULTIPLE_CHOICE
        assert split_call_count["count"] == 0
    finally:
        ocr_extractor.process_submission_pdf = original_process
        student_file._split_question_response_image = original_split
        student_file._classify_question_image_path = original_classify


def test_build_student_submission_document_prefers_focus_crop_for_ollama_fields(
    tmp_path: Path,
) -> None:
    output_dir = tmp_path / "out"
    submission_dir = output_dir / "student-0003"
    response_dir = submission_dir / "responses"
    field_dir = submission_dir / "field_crops"
    response_dir.mkdir(parents=True, exist_ok=True)
    field_dir.mkdir(parents=True, exist_ok=True)

    q1 = response_dir / "q1.png"
    name_crop = field_dir / "name_p1.png"
    sid_crop = field_dir / "sid_p1.png"

    Image.new("RGB", (300, 160), color=(255, 255, 255)).save(q1)
    Image.new("RGB", (500, 120), color=(255, 255, 255)).save(name_crop)
    Image.new("RGB", (500, 120), color=(255, 255, 255)).save(sid_crop)

    def _fake_process_submission_pdf(
        *_args: object, **_kwargs: object
    ) -> SubmissionResult:
        return SubmissionResult(
            filename="student-0003.pdf",
            version_validated=True,
            fields=[
                FieldExtractionResult(
                    field_id="student_name",
                    ocr_result=OcrResult(text="", confidence=0.0, bbox_px=(0, 0, 0, 0)),
                    validated=True,
                    crop_path=str(name_crop),
                ),
                FieldExtractionResult(
                    field_id="student_id",
                    ocr_result=OcrResult(text="", confidence=0.0, bbox_px=(0, 0, 0, 0)),
                    validated=True,
                    crop_path=str(sid_crop),
                ),
            ],
            questions=[
                QuestionExtractionResult(
                    question_id="q1",
                    page_number=1,
                    output_path=str(q1),
                )
            ],
        )

    def _fake_extract_field_text(
        *,
        image_path: str | Path,
        field_kind: str,
        config: OllamaVisionConfig,
    ) -> str:
        _ = field_kind, config
        if Path(image_path) == name_crop:
            return "Taylor Student"
        return "name"

    original_process = ocr_extractor.process_submission_pdf
    original_extract_field_text = ocr_ollama_vlm.extract_field_text
    try:
        ocr_extractor.process_submission_pdf = _fake_process_submission_pdf
        ocr_ollama_vlm.extract_field_text = _fake_extract_field_text

        result = student_file.build_student_submission_document(
            pdf_path=tmp_path / "student-0003.pdf",
            output_dir=output_dir,
            ocr_config=OcrConfig(),
            # OllamaVisionReader forwards this config to the (monkeypatched)
            # ollama_vlm.extract_field_text itself, so this now also
            # exercises the reader's forwarding rather than a bare config.
            vision_reader=OllamaVisionReader(
                config=OllamaVisionConfig(model="custom-model:latest")
            ),
            skip_ollama_qa=True,
        )

        assert result.document.student_name == "Taylor Student"
    finally:
        ocr_extractor.process_submission_pdf = original_process
        ocr_ollama_vlm.extract_field_text = original_extract_field_text


def test_build_student_submission_document_uses_structured_title_metadata(
    tmp_path: Path,
) -> None:
    output_dir = tmp_path / "out"
    submission_dir = output_dir / "student-0004"
    response_dir = submission_dir / "responses"
    field_dir = submission_dir / "field_crops"
    response_dir.mkdir(parents=True, exist_ok=True)
    field_dir.mkdir(parents=True, exist_ok=True)

    q1 = response_dir / "q1.png"
    title_crop = field_dir / "title_p1.png"
    Image.new("RGB", (300, 160), color=(255, 255, 255)).save(q1)
    Image.new("RGB", (500, 120), color=(255, 255, 255)).save(title_crop)

    def _fake_process_submission_pdf(
        *_args: object, **_kwargs: object
    ) -> SubmissionResult:
        return SubmissionResult(
            filename="student-0004.pdf",
            version_validated=True,
            title_crop_path=str(title_crop),
            fields=[],
            questions=[
                QuestionExtractionResult(
                    question_id="q1",
                    page_number=1,
                    output_path=str(q1),
                )
            ],
        )

    def _fake_extract_title_metadata(
        *,
        image_path: str | Path,
        config: OllamaVisionConfig,
    ) -> TitleMetadataResult:
        _ = image_path, config
        return TitleMetadataResult(
            course_code="CS146",
            assignment_title="Quiz 1",
            assignment_version="A",
            raw_title="CS146: Quiz 1 (A)",
        )

    original_process = ocr_extractor.process_submission_pdf
    original_extract_title_metadata = ocr_ollama_vlm.extract_title_metadata
    progress: list[str] = []
    try:
        ocr_extractor.process_submission_pdf = _fake_process_submission_pdf
        ocr_ollama_vlm.extract_title_metadata = _fake_extract_title_metadata

        result = student_file.build_student_submission_document(
            pdf_path=tmp_path / "student-0004.pdf",
            output_dir=output_dir,
            ocr_config=OcrConfig(),
            # OllamaVisionReader forwards this config to the (monkeypatched)
            # ollama_vlm.extract_title_metadata itself, so this now also
            # exercises the reader's forwarding rather than a bare config.
            vision_reader=OllamaVisionReader(
                config=OllamaVisionConfig(model="custom-model:latest")
            ),
            skip_ollama_qa=True,
            progress_callback=progress.append,
        )

        assert not [message for message in progress if "title OCR failed" in message]
        assert result.document.course_code == "CS146"
        assert result.document.assignment_title == "Quiz 1"
        assert result.document.assignment_version == "A"
    finally:
        ocr_extractor.process_submission_pdf = original_process
        ocr_ollama_vlm.extract_title_metadata = original_extract_title_metadata
