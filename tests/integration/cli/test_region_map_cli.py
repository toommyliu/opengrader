from __future__ import annotations

from pathlib import Path

from PIL import Image
from unit.cli.test_region_map_cli import _image_only_pdf, _write_map, assignment


def test_an_assignment_with_no_text_layer_extracts_against_its_region_map(
    tmp_path: Path, monkeypatch
) -> None:
    import opengrader.cli.submission_extractor as extractor_cli
    from opengrader.core import app_config

    monkeypatch.setattr(app_config, "ensure_ready", lambda *_a, **_k: None)

    assignment = _image_only_pdf(tmp_path / "paper-assignment.pdf", pages=2, marker="BLANK")
    scans = tmp_path / "scans"
    scans.mkdir()
    _image_only_pdf(scans / "submission-0001.pdf", pages=2, marker="STUDENT")

    map_path = _write_map(assignment, tmp_path / "paper-assignment.regions.json")
    output = tmp_path / "out"

    extractor_cli.run_cli(
        [
            "--input",
            str(scans),
            "--output",
            str(output),
            "--region-map",
            str(map_path),
            "--no-ollama-qa",
            "--dpi",
            "150",
        ]
    )

    markdown = output / "submission-0001" / "submission-0001.submission.md"
    assert markdown.exists()

    from opengrader.core.submissions.student_file import load_student_submission_markdown

    document = load_student_submission_markdown(markdown)
    assert document.assignment_title == "Paper Midterm"
    assert [question.question_id for question in document.questions] == ["q1", "q2"]

    expected = {
        "q1": (1, (0.08, 0.30, 0.84, 0.20)),
        "q2": (2, (0.08, 0.55, 0.84, 0.25)),
    }
    page_w, page_h = 1275, 1650
    for question in document.questions:
        page, bbox = expected[question.question_id]

        assert len(question.source_segments) == 1
        assert question.source_segments[0].page_number == page
        assert question.source_segments[0].bbox_norm == bbox

        crop_path = markdown.parent / question.response_image_path
        assert crop_path.exists()
        with Image.open(crop_path) as crop:
            assert crop.size == (
                round(bbox[2] * page_w),
                round(bbox[3] * page_h),
            )

    assert (markdown.parent / "identifiers" / "name.png").exists()
    assert (markdown.parent / "identifiers" / "id.png").exists()
