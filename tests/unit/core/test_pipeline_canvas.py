"""A Canvas "Download Submissions" zip, or its folder, in a class folder and a run."""

from __future__ import annotations

import zipfile
from pathlib import Path

import fitz
import pytest

from opengrader.cli import automated_grading, submission_extractor, submission_splitter
from opengrader.core.class_folder import scan_class_folder
from opengrader.core.pipeline import (
    CANVAS_DOWNLOAD_DIRNAME,
    CANVAS_IMPORT_COMMAND,
    STAGE_EXTRACT,
    STAGE_SCAN_CHECK,
    STAGE_SPLIT,
    PipelineRequest,
    StageStatus,
    plan_pipeline,
    run_pipeline,
)


def _pdf_bytes(pages: int = 1) -> bytes:
    doc = fitz.open()
    for index in range(pages):
        doc.new_page(width=612, height=792).insert_text((72, 100), f"page {index + 1}")
    data = doc.tobytes()
    doc.close()
    return data


UPLOADS = {
    "smithjohn_1001_501_quiz.pdf": _pdf_bytes(2),
    "doejane_late_1002_502_quiz.pdf": _pdf_bytes(2),
}


def _canvas_zip(folder: Path, name: str = "submissions.zip") -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / name
    with zipfile.ZipFile(path, "w") as archive:
        for member, data in UPLOADS.items():
            archive.writestr(member, data)
    return path


def _canvas_folder(folder: Path) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    for member, data in UPLOADS.items():
        (folder / member).write_bytes(data)
    return folder


# ------------------------------------------------------------------ class folder


def test_a_canvas_zip_in_the_class_folder_is_the_scan(tmp_path) -> None:
    archive = _canvas_zip(tmp_path)
    (tmp_path / "template.pdf").write_bytes(_pdf_bytes())
    found = scan_class_folder(tmp_path)
    assert found.scan == archive
    assert found.blank_template == tmp_path / "template.pdf"


def test_the_folder_canvas_s_zip_unzips_to_is_the_scan_even_named_submissions(tmp_path) -> None:
    folder = _canvas_folder(tmp_path / "submissions")
    found = scan_class_folder(tmp_path)
    assert found.scan == folder
    assert found.submissions is None


def test_a_zip_and_the_folder_it_unzipped_to_are_one_download(tmp_path) -> None:
    _canvas_zip(tmp_path)
    folder = _canvas_folder(tmp_path / "submissions")
    found = scan_class_folder(tmp_path)
    assert found.scan == folder
    assert found.ambiguities == ()


def test_the_pdfs_a_previous_run_made_from_the_download_are_not_a_second_scan(tmp_path) -> None:
    archive = _canvas_zip(tmp_path)
    _canvas_folder(tmp_path / "student-pdfs")
    found = scan_class_folder(tmp_path)
    assert found.scan == archive and found.ambiguities == ()


def test_a_scanned_bundle_beside_a_canvas_zip_is_asked_about(tmp_path) -> None:
    _canvas_zip(tmp_path)
    (tmp_path / "scan.pdf").write_bytes(_pdf_bytes())
    found = scan_class_folder(tmp_path)
    assert found.scan is None
    assert found.ambiguity("scan") is not None


# ------------------------------------------------------------------ pipeline


class _Recorder:
    def __init__(self, submissions_dir: Path) -> None:
        self.calls: list[tuple[str, list[str]]] = []
        self.submissions_dir = submissions_dir

    def split(self, argv, **_kwargs) -> None:
        self.calls.append((STAGE_SPLIT, list(argv)))

    def extract(self, argv, **_kwargs) -> None:
        self.calls.append((STAGE_EXTRACT, list(argv)))
        source = Path(argv[argv.index("--input") + 1])
        for pdf in source.glob("*.pdf"):
            folder = self.submissions_dir / pdf.stem
            folder.mkdir(parents=True, exist_ok=True)
            (folder / f"{pdf.stem}.submission.md").write_text("# stub\n", encoding="utf-8")

    def grade(self, argv, **_kwargs) -> None:
        self.calls.append(("auto-grade", list(argv)))


@pytest.fixture
def recorder(monkeypatch, tmp_path) -> _Recorder:
    recorder = _Recorder(tmp_path / "class" / "submissions")
    monkeypatch.setattr(submission_splitter, "run_cli", recorder.split)
    monkeypatch.setattr(submission_extractor, "run_cli", recorder.extract)
    monkeypatch.setattr(automated_grading, "run_cli", recorder.grade)
    return recorder


def test_a_canvas_download_is_unpacked_instead_of_split_and_never_scan_checked(tmp_path) -> None:
    request = PipelineRequest(scan=_canvas_zip(tmp_path / "class"), output_dir=tmp_path / "class")
    plans = {plan.stage: plan for plan in plan_pipeline(request)}
    assert plans[STAGE_SCAN_CHECK].status is StageStatus.SKIPPED
    assert plans[STAGE_SPLIT].will_run
    assert plans[STAGE_SPLIT].argv[0] == CANVAS_IMPORT_COMMAND
    extract = plans[STAGE_EXTRACT].argv
    assert extract[extract.index("--input") + 1] == str(request.split_dir)


def test_a_run_turns_the_zip_into_one_pdf_per_student_then_reads_those(tmp_path, recorder) -> None:
    folder = tmp_path / "class"
    request = PipelineRequest(scan=_canvas_zip(folder), output_dir=folder, auto_grade=False)
    report = run_pipeline(request)

    split = report.stage(STAGE_SPLIT)
    assert split.status is StageStatus.RAN, split.message
    assert "2 student PDF(s)" in split.message and "1 marked late" in split.message
    assert sorted(path.name for path in request.split_dir.glob("*.pdf")) == [
        "doejane_late_1002_502.pdf",
        "smithjohn_1001_501.pdf",
    ]
    assert STAGE_SPLIT not in [stage for stage, _ in recorder.calls]  # the splitter never ran
    assert report.submission_count == 2

    again = run_pipeline(request)
    assert again.stage(STAGE_SPLIT).status is StageStatus.REUSED


def test_canvas_s_submissions_folder_is_moved_aside_for_the_results(tmp_path, recorder) -> None:
    folder = tmp_path / "class"
    download = _canvas_folder(folder / "submissions")
    statuses: list[str] = []

    class _Progress:
        def __getattr__(self, _name):
            return lambda *args, **kwargs: None

        def status(self, message: str) -> None:
            statuses.append(message)

    report = run_pipeline(
        PipelineRequest(scan=download, output_dir=folder, auto_grade=False),
        progress=_Progress(),  # type: ignore[arg-type]
    )

    moved = folder / CANVAS_DOWNLOAD_DIRNAME
    assert sorted(path.name for path in moved.iterdir()) == sorted(UPLOADS)
    assert any("Moved the Canvas download" in message for message in statuses)
    assert report.submission_count == 2
    assert sorted(
        path.name for path in (folder / "submissions").iterdir() if not path.name.startswith(".")
    ) == [
        "doejane_late_1002_502",
        "smithjohn_1001_501",
    ]
    # And the class folder now reads as the download plus its results.
    found = scan_class_folder(folder)
    assert found.scan == moved and found.submissions == folder / "submissions"


def test_a_submissions_folder_that_already_holds_results_is_never_moved(tmp_path, recorder) -> None:
    folder = tmp_path / "class"
    download = _canvas_folder(folder / "submissions")
    (download / "old").mkdir()
    (download / "old" / "old.submission.md").write_text("# stub\n", encoding="utf-8")
    run_pipeline(PipelineRequest(scan=download, output_dir=folder, auto_grade=False))
    assert download.is_dir() and not (folder / CANVAS_DOWNLOAD_DIRNAME).exists()
