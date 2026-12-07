import subprocess
import sys
from pathlib import Path

import fitz
import pytest

from opengrader.core.submissions.batch import (
    ExtractionJob,
    run_extraction_batch,
)


def _text_layer_pdf(path: Path, student_id: str, name: str) -> None:
    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    page.insert_text((72, 72), "CS146 Quiz 1")
    page.insert_text((72, 96), f"Name: {name}")
    page.insert_text((72, 112), f"ID: {student_id}")
    page.insert_text((72, 160), "1. (10 points) What is a stack?")
    page.insert_text((72, 180), "A LIFO data structure.")
    doc.save(str(path))
    doc.close()


@pytest.fixture
def spawned_batch(tmp_path):
    scans = tmp_path / "scans"
    out = tmp_path / "out"
    scans.mkdir()
    people = [("111111111", "Ann Lee"), ("222222222", "Bob Kim"), ("333333333", "Cara Diaz")]
    for index, (student_id, name) in enumerate(people, start=1):
        _text_layer_pdf(scans / f"submission-{index:04d}.pdf", student_id, name)

    jobs = [
        ExtractionJob(pdf_path=pdf, output_dir=out, source_sha256=f"sha-{pdf.stem}")
        for pdf in sorted(scans.glob("*.pdf"))
    ]
    return people, out, run_extraction_batch(jobs, workers=2)


def test_workers_extract_every_submission_correctly(spawned_batch) -> None:
    people, out, report = spawned_batch
    assert report.workers == 2
    assert [o.status for o in report.outcomes] == ["extracted"] * 3
    for (student_id, name), outcome in zip(people, report.outcomes):
        assert outcome.student_id == student_id
        assert outcome.student_name == name
        text = Path(outcome.markdown_path).read_text()
        assert "A LIFO data structure." in text


def test_outcomes_come_back_in_input_order(spawned_batch) -> None:
    _people, _out, report = spawned_batch
    assert [o.key for o in report.outcomes] == [
        "submission-0001",
        "submission-0002",
        "submission-0003",
    ]


def test_worker_outputs_are_recorded_relative_to_the_output_dir(spawned_batch) -> None:
    _people, _out, report = spawned_batch
    assert report.outcomes[0].outputs == (
        "submission-0001/submission-0001.submission.md",
    )


def test_status_messages_cross_the_process_boundary(tmp_path) -> None:
    scans = tmp_path / "scans"
    scans.mkdir()
    for index in range(1, 3):
        _text_layer_pdf(scans / f"submission-{index:04d}.pdf", f"{index}" * 9, f"S{index}")

    statuses: list[str] = []
    jobs = [
        ExtractionJob(pdf_path=pdf, output_dir=tmp_path / "out")
        for pdf in sorted(scans.glob("*.pdf"))
    ]
    run_extraction_batch(jobs, workers=2, status_callback=statuses.append)
    assert any("text layer" in message for message in statuses)


def test_a_broken_pdf_fails_only_its_own_submission(tmp_path) -> None:
    scans = tmp_path / "scans"
    scans.mkdir()
    _text_layer_pdf(scans / "submission-0001.pdf", "111111111", "Ann Lee")
    (scans / "submission-0002.pdf").write_bytes(b"not a pdf at all")

    jobs = [
        ExtractionJob(pdf_path=pdf, output_dir=tmp_path / "out")
        for pdf in sorted(scans.glob("*.pdf"))
    ]
    report = run_extraction_batch(jobs, workers=2)
    assert [o.status for o in report.outcomes] == ["extracted", "failed"]
    assert report.failed[0].error


_STDERR_LIKE_TEXTUAL = r"""
import sys
from concurrent.futures import ProcessPoolExecutor
import multiprocessing

from opengrader.core.submissions.batch import _ensure_resource_tracker


class PrintCapture:  # what Textual puts in sys.stderr while an app runs
    def write(self, text):
        return len(text)

    def flush(self):
        pass

    def fileno(self):
        return -1


if __name__ == "__main__":  # spawn re-imports this script in the worker
    capture = PrintCapture()
    sys.stderr = capture
    try:
        _ensure_resource_tracker()
        assert sys.stderr is capture
        context = multiprocessing.get_context("spawn")
        with ProcessPoolExecutor(1, mp_context=context) as pool:
            print(pool.submit(abs, -7).result())
    except BaseException:
        import traceback

        traceback.print_exc(file=sys.__stderr__)
        raise
"""


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX resource tracker only")
def test_spawn_pool_starts_while_stderr_has_no_file_descriptor(tmp_path):
    # 2026-11-05: Launch Grading in classic failed at extract with
    # "ValueError: bad value(s) in fds_to_keep" — Textual's stderr has
    # fileno() == -1. A fresh interpreter, so no tracker is running yet.
    script = tmp_path / "spawn_check.py"
    script.write_text(_STDERR_LIKE_TEXTUAL)
    result = subprocess.run(
        [sys.executable, str(script)], capture_output=True, text=True, timeout=120
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "7"
