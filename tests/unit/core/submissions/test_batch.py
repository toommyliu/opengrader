from pathlib import Path


from opengrader.core.submissions.batch import (
    AUTO_WORKER_CAP,
    VLM_AUTO_WORKER_CAP,
    ExtractionJob,
    document_outputs,
    resolve_worker_count,
    run_extraction_batch,
)
from opengrader.core.submissions.processor import ExtractionProgress
from opengrader.core.submissions.student_file import (
    StudentSubmissionDocument,
    StudentSubmissionQuestion,
)


def _job(tmp_path: Path, name: str) -> ExtractionJob:
    return ExtractionJob(
        pdf_path=tmp_path / "scans" / f"{name}.pdf",
        output_dir=tmp_path / "out",
        source_sha256=f"sha-{name}",
    )


def _document(student_id: str = "111", name: str = "Ann Lee") -> StudentSubmissionDocument:
    return StudentSubmissionDocument(
        student_name=name,
        student_id=student_id,
        course_code=None,
        assignment_title="Quiz",
        assignment_version=None,
        source_pdf="x.pdf",
        questions=[],
    )


def _builder(tmp_path: Path, *, fails: set[str] = frozenset()):
    seen: list[str] = []

    def build(**kwargs):
        stem = Path(kwargs["pdf_path"]).stem
        seen.append(stem)
        if stem in fails:
            raise ValueError(f"bad scan: {stem}")
        return _document(), Path(kwargs["output_dir"]) / stem / f"{stem}.submission.md"

    build.seen = seen  # type: ignore[attr-defined]
    return build


def test_single_job_never_starts_a_pool() -> None:
    assert resolve_worker_count(None, 1, vlm_active=False) == 1
    assert resolve_worker_count(16, 1, vlm_active=False) == 1


def test_auto_never_exceeds_the_job_count() -> None:
    assert resolve_worker_count(None, 3, vlm_active=False) == 3


def test_auto_respects_the_plain_cap(monkeypatch) -> None:
    monkeypatch.setattr("os.cpu_count", lambda: 64)
    assert resolve_worker_count(None, 100, vlm_active=False) == AUTO_WORKER_CAP


def test_auto_uses_the_lower_cap_when_the_vision_model_is_active(monkeypatch) -> None:
    monkeypatch.setattr("os.cpu_count", lambda: 64)
    assert resolve_worker_count(None, 100, vlm_active=True) == VLM_AUTO_WORKER_CAP


def test_auto_never_exceeds_the_cpu_count(monkeypatch) -> None:
    monkeypatch.setattr("os.cpu_count", lambda: 2)
    assert resolve_worker_count(None, 100, vlm_active=False) == 2


def test_explicit_request_overrides_the_cap(monkeypatch) -> None:
    monkeypatch.setattr("os.cpu_count", lambda: 2)
    assert resolve_worker_count(32, 100, vlm_active=False) == 32


def test_unknown_cpu_count_falls_back_to_one(monkeypatch) -> None:
    monkeypatch.setattr("os.cpu_count", lambda: None)
    assert resolve_worker_count(None, 100, vlm_active=False) == 1


def test_empty_batch_reports_nothing(tmp_path) -> None:
    report = run_extraction_batch([], workers=4)
    assert report.outcomes == [] and report.workers == 0


def test_every_job_is_extracted_once(tmp_path) -> None:
    build = _builder(tmp_path)
    jobs = [_job(tmp_path, f"submission-{n:04d}") for n in range(1, 4)]
    report = run_extraction_batch(jobs, workers=1, build=build)
    assert build.seen == ["submission-0001", "submission-0002", "submission-0003"]
    assert [o.status for o in report.outcomes] == ["extracted"] * 3


def test_outcome_carries_identity_and_source_hash(tmp_path) -> None:
    build = _builder(tmp_path)
    report = run_extraction_batch([_job(tmp_path, "submission-0001")], build=build)
    outcome = report.outcomes[0]
    assert outcome.student_id == "111"
    assert outcome.identity == "Ann Lee (111)"
    assert outcome.source_sha256 == "sha-submission-0001"


def test_unidentified_submission_says_so(tmp_path) -> None:
    def build(**kwargs):
        stem = Path(kwargs["pdf_path"]).stem
        return _document(student_id="", name=""), Path(kwargs["output_dir"]) / f"{stem}.md"

    report = run_extraction_batch([_job(tmp_path, "s1")], build=build)
    assert report.outcomes[0].identity == "Unidentified"


def test_a_failing_scan_becomes_a_failed_outcome_not_an_exception(tmp_path) -> None:
    build = _builder(tmp_path, fails={"submission-0002"})
    jobs = [_job(tmp_path, f"submission-{n:04d}") for n in range(1, 4)]
    report = run_extraction_batch(jobs, workers=1, build=build)
    assert [o.status for o in report.outcomes] == ["extracted", "failed", "extracted"]
    assert "bad scan: submission-0002" in report.failed[0].error
    assert len(report.extracted) == 2


def test_fail_fast_stops_after_the_first_failure(tmp_path) -> None:
    build = _builder(tmp_path, fails={"submission-0001"})
    jobs = [_job(tmp_path, f"submission-{n:04d}") for n in range(1, 4)]
    report = run_extraction_batch(jobs, workers=1, build=build, fail_fast=True)
    assert build.seen == ["submission-0001"]
    assert len(report.outcomes) == 1


def test_on_outcome_fires_per_submission(tmp_path) -> None:
    build = _builder(tmp_path)
    jobs = [_job(tmp_path, f"submission-{n:04d}") for n in range(1, 4)]
    seen: list[str] = []
    run_extraction_batch(jobs, workers=1, build=build, on_outcome=lambda o: seen.append(o.key))
    assert seen == ["submission-0001", "submission-0002", "submission-0003"]


def test_a_custom_builder_forces_single_process(tmp_path) -> None:
    build = _builder(tmp_path)
    jobs = [_job(tmp_path, f"submission-{n:04d}") for n in range(1, 5)]
    report = run_extraction_batch(jobs, workers=4, build=build)
    assert report.workers == 1


def test_the_interactive_resolver_forces_single_process(tmp_path) -> None:
    build = _builder(tmp_path)
    jobs = [_job(tmp_path, f"submission-{n:04d}") for n in range(1, 5)]
    report = run_extraction_batch(
        jobs, workers=4, build=build, resolve_ambiguous=lambda *_a: None
    )
    assert report.workers == 1


def test_the_resolver_reaches_the_builder(tmp_path) -> None:
    captured: dict = {}

    def build(**kwargs):
        captured.update(kwargs)
        return _document(), Path(kwargs["output_dir"]) / "x.md"

    resolver = lambda *_a: None  # noqa: E731
    run_extraction_batch([_job(tmp_path, "s1")], build=build, resolve_ambiguous=resolver)
    assert captured["resolve_ambiguous"] is resolver


def test_progress_and_status_reach_the_caller_in_process(tmp_path) -> None:
    ticks: list[tuple[str, str]] = []
    statuses: list[str] = []

    def build(**kwargs):
        kwargs["progress"].file_start("s1.pdf", 2)
        kwargs["progress"].response("s1.pdf", "q1")
        kwargs["progress_callback"]("Extracting from text layer...")
        return _document(), Path(kwargs["output_dir"]) / "x.md"

    run_extraction_batch(
        [_job(tmp_path, "s1")],
        build=build,
        progress=ExtractionProgress(on_response=lambda *a: ticks.append(a)),
        status_callback=statuses.append,
    )
    assert ticks == [("s1.pdf", "q1")]
    assert statuses == ["Extracting from text layer..."]


def test_document_outputs_lists_markdown_and_every_crop(tmp_path) -> None:
    document = StudentSubmissionDocument(
        student_name="Ann",
        student_id="1",
        course_code=None,
        assignment_title="Quiz",
        assignment_version=None,
        source_pdf="x.pdf",
        name_image_path="identifiers/name.png",
        id_image_path="identifiers/id.png",
        questions=[
            StudentSubmissionQuestion(
                question_id="q1",
                prompt="p",
                possible_points=1.0,
                response_image_path="responses/q1.png",
                response_text="",
            ),
            StudentSubmissionQuestion(
                question_id="q2",
                prompt="p",
                possible_points=1.0,
                response_image_path=None,
                response_text="typed",
            ),
        ],
    )
    markdown = tmp_path / "sub" / "sub.submission.md"
    assert document_outputs(tmp_path, document, markdown) == (
        "sub/sub.submission.md",
        "sub/identifiers/name.png",
        "sub/identifiers/id.png",
        "sub/responses/q1.png",
    )
