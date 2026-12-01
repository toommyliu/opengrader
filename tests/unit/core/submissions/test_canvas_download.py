from __future__ import annotations

import zipfile
from pathlib import Path

import fitz
import pytest
from PIL import Image

from opengrader.core.submissions.canvas_download import (
    CANVAS_IMPORT_FILENAME,
    CanvasFileName,
    CanvasImportError,
    canvas_file_identity,
    canvas_user_ids,
    import_canvas_download,
    looks_like_canvas_download,
    match_canvas_student,
    parse_canvas_filename,
)
from opengrader.core.submissions.processor import _apply_roster_identity, _RosterEntry
from opengrader.core.submissions.student_file import StudentSubmissionDocument


def _pdf_bytes(pages: int = 1, text: str = "answer") -> bytes:
    doc = fitz.open()
    for index in range(pages):
        doc.new_page(width=612, height=792).insert_text((72, 100), f"{text} {index + 1}")
    data = doc.tobytes()
    doc.close()
    return data


def _photo_bytes() -> bytes:
    import io

    image = Image.new("RGB", (850, 1100), "white")
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG")
    return buffer.getvalue()


def _zip(path: Path, members: dict[str, bytes]) -> Path:
    with zipfile.ZipFile(path, "w") as archive:
        for name, data in members.items():
            archive.writestr(name, data)
    return path


def _pages(path: Path) -> int:
    with fitz.open(path) as doc:
        return doc.page_count


# ------------------------------------------------------------------ names


def test_a_canvas_file_name_is_read_into_its_parts() -> None:
    parsed = parse_canvas_filename("smithjohn_123456_7890123_Quiz 1-1.pdf")
    assert parsed == CanvasFileName(
        name_key="smithjohn",
        user_id="123456",
        submission_id="7890123",
        original="Quiz 1-1.pdf",
    )


def test_late_is_noticed_in_either_case() -> None:
    assert parse_canvas_filename("smithjohn_late_123456_789_hw.pdf").late
    assert parse_canvas_filename("smithjohn_LATE_123456_789_hw.pdf").late


def test_anonymous_grading_names_no_one() -> None:
    assert parse_canvas_filename("anonymous_123456_789_hw.pdf").name_key == ""


def test_names_a_teacher_gave_files_are_not_canvas_names() -> None:
    for name in ("quiz_1_alice.pdf", "submission-0001.pdf", "alice.pdf", "scan_2026_11.pdf"):
        assert parse_canvas_filename(name) is None, name


def test_the_pdf_written_for_a_student_keeps_canvas_s_name_without_the_upload_s() -> None:
    parsed = parse_canvas_filename("smithjohn_late_123456_789_page 1.jpg")
    assert parsed.stem == "smithjohn_late_123456_789"
    assert parse_canvas_filename(parsed.stem + ".pdf").user_id == "123456"


# ------------------------------------------------------------------ detection


def test_a_canvas_zip_and_its_folder_are_recognised(tmp_path) -> None:
    archive = _zip(
        tmp_path / "submissions.zip",
        {"smithjohn_1001_501_q.pdf": _pdf_bytes(), "doejane_1002_502_q.pdf": _pdf_bytes()},
    )
    folder = tmp_path / "unzipped"
    folder.mkdir()
    (folder / "smithjohn_1001_501_q.pdf").write_bytes(_pdf_bytes())
    (folder / "._smithjohn_1001_501_q.pdf").write_bytes(b"resource fork")

    assert looks_like_canvas_download(archive)
    assert looks_like_canvas_download(folder)


def test_a_folder_of_split_scans_is_not_a_canvas_download(tmp_path) -> None:
    folder = tmp_path / "student-pdfs"
    folder.mkdir()
    for index in range(3):
        (folder / f"submission-{index:04d}.pdf").write_bytes(_pdf_bytes())
    (folder / "smithjohn_1001_501_q.pdf").write_bytes(_pdf_bytes())

    assert not looks_like_canvas_download(folder)
    # One Canvas-looking name among a teacher's own files is not trusted.
    assert canvas_file_identity(folder / "smithjohn_1001_501_q.pdf") is None


def test_an_ordinary_zip_is_not_a_canvas_download(tmp_path) -> None:
    assert not looks_like_canvas_download(_zip(tmp_path / "x.zip", {"notes.txt": b"hi"}))
    (tmp_path / "broken.zip").write_bytes(b"not a zip")
    assert not looks_like_canvas_download(tmp_path / "broken.zip")


# ------------------------------------------------------------------ import


def test_each_student_gets_one_pdf_and_a_students_several_uploads_are_joined_in_order(tmp_path) -> None:
    archive = _zip(
        tmp_path / "submissions.zip",
        {
            "smithjohn_1001_501_page10.pdf": _pdf_bytes(1, "ten"),
            "smithjohn_1001_501_page2.pdf": _pdf_bytes(2, "two"),
            "doejane_1002_502_quiz.pdf": _pdf_bytes(3),
        },
    )
    report = import_canvas_download(archive, tmp_path / "out")

    by_name = {item.canvas.name_key: item for item in report.students}
    assert set(by_name) == {"smithjohn", "doejane"}
    assert by_name["smithjohn"].uploads == ("smithjohn_1001_501_page2.pdf", "smithjohn_1001_501_page10.pdf")
    assert _pages(by_name["smithjohn"].output_pdf) == 3
    assert _pages(by_name["doejane"].output_pdf) == 3
    assert by_name["doejane"].output_pdf.name == "doejane_1002_502.pdf"
    with fitz.open(by_name["smithjohn"].output_pdf) as doc:
        assert "two 1" in doc[0].get_text()  # page2 before page10
    assert len(report.joined) == 1


def test_a_single_pdf_upload_is_copied_byte_for_byte(tmp_path) -> None:
    data = _pdf_bytes(2)
    archive = _zip(tmp_path / "s.zip", {"doejane_1002_502_quiz.pdf": data})
    report = import_canvas_download(archive, tmp_path / "out")
    assert report.students[0].output_pdf.read_bytes() == data


def test_photos_become_pages_and_word_files_are_reported_not_dropped_silently(tmp_path) -> None:
    archive = _zip(
        tmp_path / "s.zip",
        {
            "smithjohn_1001_501_IMG_1.jpg": _photo_bytes(),
            "smithjohn_1001_501_IMG_2.jpg": _photo_bytes(),
            "doejane_1002_502_essay.docx": b"PK word",
            "leeann_1003_503_text.html": b"<p>typed</p>",
        },
    )
    report = import_canvas_download(archive, tmp_path / "out")

    assert [item.canvas.name_key for item in report.students] == ["smithjohn"]
    assert report.students[0].photos == 2
    assert _pages(report.students[0].output_pdf) == 2
    reasons = {item.filename: item.reason for item in report.skipped}
    assert "Word file" in reasons["doejane_1002_502_essay.docx"]
    assert "text entry" in reasons["leeann_1003_503_text.html"]
    assert "could not be used" in report.summary()


def test_a_broken_upload_is_skipped_and_the_rest_of_the_class_is_still_made(tmp_path) -> None:
    archive = _zip(
        tmp_path / "s.zip",
        {"smithjohn_1001_501_a.pdf": b"%PDF-1.4 garbage", "doejane_1002_502_b.pdf": _pdf_bytes()},
    )
    report = import_canvas_download(archive, tmp_path / "out")
    assert [item.canvas.name_key for item in report.students] == ["doejane"]
    assert report.skipped[0].filename == "smithjohn_1001_501_a.pdf"


def test_a_zip_with_nothing_gradable_is_refused_with_the_reason(tmp_path) -> None:
    archive = _zip(tmp_path / "s.zip", {"doejane_1002_502_essay.docx": b"x"})
    with pytest.raises(CanvasImportError, match="no PDF or photo"):
        import_canvas_download(archive, tmp_path / "out")


def test_a_zip_member_cannot_write_outside_the_output_folder(tmp_path) -> None:
    archive = _zip(tmp_path / "s.zip", {"../../smithjohn_1001_501_evil.pdf": _pdf_bytes()})
    out = tmp_path / "deep" / "out"
    report = import_canvas_download(archive, out)
    assert report.students[0].output_pdf.parent == out
    assert not (tmp_path / "smithjohn_1001_501_evil.pdf").exists()


def test_re_importing_keeps_unchanged_pdfs_and_removes_only_its_own_stale_ones(tmp_path) -> None:
    out = tmp_path / "out"
    upload = _pdf_bytes()
    first = _zip(
        tmp_path / "a.zip",
        {"smithjohn_1001_501_q.pdf": upload, "doejane_1002_502_q.pdf": _pdf_bytes()},
    )
    import_canvas_download(first, out)
    kept = out / "smithjohn_1001_501.pdf"
    stamp = kept.stat().st_mtime_ns
    (out / "teacher-notes.pdf").write_bytes(_pdf_bytes())

    second = _zip(tmp_path / "a.zip", {"smithjohn_1001_501_q.pdf": upload})
    report = import_canvas_download(second, out)

    assert report.reused == 1
    assert kept.stat().st_mtime_ns == stamp
    assert report.removed == ("doejane_1002_502.pdf",)
    assert not (out / "doejane_1002_502.pdf").exists()
    assert (out / "teacher-notes.pdf").exists()
    assert (out / ".opengrader" / CANVAS_IMPORT_FILENAME).exists()


def test_an_unzipped_folder_imports_like_the_zip(tmp_path) -> None:
    folder = tmp_path / "submissions"
    folder.mkdir()
    (folder / "smithjohn_1001_501_q.pdf").write_bytes(_pdf_bytes(2))
    report = import_canvas_download(folder, tmp_path / "out")
    assert _pages(report.students[0].output_pdf) == 2
    assert canvas_file_identity(report.students[0].output_pdf).name_key == "smithjohn"


# ------------------------------------------------------------------ matching


ROSTER = [
    _RosterEntry(student_id="900000001", name="John Smith"),
    _RosterEntry(student_id="900000002", name="Jane Doe"),
    _RosterEntry(student_id="900000003", name="José O'Brien"),
    _RosterEntry(student_id="900000004", name="Ann Lee"),
    _RosterEntry(student_id="900000005", name="Ann Lee"),
]


def _canvas(name: str, user: str = "1001") -> CanvasFileName:
    return CanvasFileName(name_key=name, user_id=user, submission_id="1")


def test_canvas_s_squashed_name_finds_the_roster_student_in_either_word_order() -> None:
    assert match_canvas_student(_canvas("smithjohn"), ROSTER).entry.student_id == "900000001"
    assert match_canvas_student(_canvas("johnsmith"), ROSTER).entry.student_id == "900000001"
    assert match_canvas_student(_canvas("obrienjose"), ROSTER).entry.student_id == "900000003"


def test_a_middle_name_canvas_has_and_the_roster_lacks_still_matches() -> None:
    assert match_canvas_student(_canvas("doejanemarie"), ROSTER).entry.student_id == "900000002"


def test_two_students_with_one_name_are_never_told_apart_by_it() -> None:
    match = match_canvas_student(_canvas("leeann"), ROSTER)
    assert match.entry is None
    assert {item.student_id for item in match.candidates} == {"900000004", "900000005"}


def test_the_canvas_user_id_settles_it_when_the_roster_is_a_gradebook_export(tmp_path) -> None:
    roster = [
        _RosterEntry(student_id="900000004", name="Ann Lee", canvas_user_id="2001"),
        _RosterEntry(student_id="900000005", name="Ann Lee", canvas_user_id="2002"),
    ]
    match = match_canvas_student(_canvas("leeann", user="2002"), roster)
    assert match.exact and match.entry.student_id == "900000005"


def test_canvas_user_ids_are_read_from_a_gradebook_export_only(tmp_path) -> None:
    gradebook = tmp_path / "gradebook.csv"
    gradebook.write_text(
        "Student,ID,SIS User ID,SIS Login ID,Section,Quiz 1\n"
        "    Points Possible,,,,,10\n"
        '"Smith, John",1001,900000001,jsmith,CS 146,\n',
        encoding="utf-8",
    )
    assert canvas_user_ids(gradebook) == {"900000001": "1001"}
    plain = tmp_path / "roster.csv"
    plain.write_text("First Name,Last Name,SID\nJohn,Smith,900000001\n", encoding="utf-8")
    assert canvas_user_ids(plain) == {}


# ------------------------------------------------------------------ extraction identity


def _document(name: str = "", student_id: str = "") -> StudentSubmissionDocument:
    return StudentSubmissionDocument(
        student_name=name,
        student_id=student_id,
        course_code=None,
        assignment_title="",
        assignment_version=None,
        source_pdf="x.pdf",
        name_confidence=40.0 if name else None,
    )


def _canvas_pdf(tmp_path: Path, stem: str) -> Path:
    folder = tmp_path / "student-pdfs"
    folder.mkdir(exist_ok=True)
    path = folder / f"{stem}.pdf"
    path.write_bytes(_pdf_bytes())
    return path


def _quiet(_message: str) -> None:
    return None


def test_a_blank_paper_is_named_from_canvas(tmp_path) -> None:
    pdf = _canvas_pdf(tmp_path, "doejane_1002_502")
    result = _apply_roster_identity(_document(), ROSTER, _quiet, pdf_path=pdf)
    assert (result.student_id, result.student_name) == ("900000002", "Jane Doe")
    assert result.id_confidence >= 80
    assert result.scan_warnings == ()


def test_canvas_wins_over_a_paper_that_reads_as_someone_else_and_says_so(tmp_path) -> None:
    pdf = _canvas_pdf(tmp_path, "doejane_1002_502")
    result = _apply_roster_identity(
        _document("John Smith", "900000001"), ROSTER, _quiet, pdf_path=pdf
    )
    assert result.student_id == "900000002"
    assert len(result.scan_warnings) == 1
    assert "Canvas says Jane Doe" in result.scan_warnings[0]
    assert "John Smith" in result.scan_warnings[0]


def test_a_paper_that_agrees_with_canvas_raises_nothing(tmp_path) -> None:
    pdf = _canvas_pdf(tmp_path, "doejane_1002_502")
    result = _apply_roster_identity(_document("Jane Doe"), ROSTER, _quiet, pdf_path=pdf)
    assert result.student_id == "900000002" and result.scan_warnings == ()


def test_a_canvas_name_shared_by_two_students_is_told_apart_by_the_paper(tmp_path) -> None:
    pdf = _canvas_pdf(tmp_path, "leeann_1003_503")
    told = _apply_roster_identity(_document("Ann Lee", "900000005"), ROSTER, _quiet, pdf_path=pdf)
    assert told.student_id == "900000005"
    untold = _apply_roster_identity(_document(), ROSTER, _quiet, pdf_path=pdf)
    assert untold.student_id == ""
    assert {item.student_id for item in untold.id_candidates} == {"900000004", "900000005"}


def test_a_canvas_name_no_one_on_the_roster_has_falls_back_to_the_paper(tmp_path) -> None:
    pdf = _canvas_pdf(tmp_path, "nobodyhere_1009_509")
    result = _apply_roster_identity(_document("John Smith"), ROSTER, _quiet, pdf_path=pdf)
    assert result.student_id == "900000001"


def test_without_a_roster_a_blank_paper_gets_canvas_s_name_flagged_for_review(tmp_path) -> None:
    pdf = _canvas_pdf(tmp_path, "doejane_1002_502")
    result = _apply_roster_identity(_document(), None, _quiet, pdf_path=pdf)
    assert result.student_name == "doejane"
    assert result.name_confidence < 80
    read = _apply_roster_identity(_document("Jane Doe"), None, _quiet, pdf_path=pdf)
    assert read.student_name == "Jane Doe"


def test_a_file_outside_a_canvas_download_is_decided_by_the_paper_alone(tmp_path) -> None:
    pdf = tmp_path / "doejane_1002_502.pdf"
    pdf.write_bytes(_pdf_bytes())
    (tmp_path / "submission-0001.pdf").write_bytes(_pdf_bytes())
    (tmp_path / "submission-0002.pdf").write_bytes(_pdf_bytes())
    result = _apply_roster_identity(_document("John Smith"), ROSTER, _quiet, pdf_path=pdf)
    assert result.student_id == "900000001"
