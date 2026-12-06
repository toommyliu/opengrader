from pathlib import Path
from unit.core.pages.test_catalog import _QR_QUESTIONS


# --- the answer key applied to a catalog -------------------------------------


# --- QR codes ---------------------------------------------------------------


def test_personalized_qr_codes_keep_two_students_apart_where_page_numbers_cannot(tmp_path: Path) -> None:
    import fitz
    import pytest

    pytest.importorskip("rapidocr")
    from opengrader.core.pages.catalog import build_catalog, scan_pages
    from opengrader.core.pages.split import plan_submissions
    from opengrader.core.pdf.templates import generate_personalized_batch
    from opengrader.core.roster import RosterStudent

    batch = tmp_path / "batch.pdf"
    students = [RosterStudent(student_id=f"10000{i}", name=name) for i, name in enumerate(["Ada Li", "Ben Ruiz", "Cy Park"], 1)]
    generate_personalized_batch(batch, students, "A", _QR_QUESTIONS, "Quiz", include_master_key=False)
    with fitz.open(str(batch)) as doc:
        length = len(doc) // len(students)
        assert length >= 4, "each paper needs several pages"
        # Ada lost her last pages and Ben his first: by page number alone,
        # Ada's 1-2 and Ben's 3..n read as one complete paper.
        keep = [i for i in range(len(doc)) if not (2 <= i < length or length <= i < length + 2)]
        scan = fitz.open()
        for i in keep:
            scan.insert_pdf(doc, from_page=i, to_page=i)
        scan.save(str(tmp_path / "scan.pdf"))
        scan.close()

    catalog = build_catalog(scan_pages([tmp_path / "scan.pdf"]), None, workers=2)
    planned = plan_submissions(catalog)

    owners = [{m.code.student_id for m in s.pages} for s in planned]
    assert owners == [{"100001"}, {"100002"}, {"100003"}]
    assert [len(s.pages) for s in planned] == [2, length - 2, length]
