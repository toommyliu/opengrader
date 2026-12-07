from pathlib import Path

import numpy as np

from opengrader.core.pages.catalog import (
    PageCatalog,
    PageGroup,
    PageMatch,
    ScanPage,
    consensus_lines,
    load_catalog,
    save_catalog,
    turn_homography,
)
from opengrader.core.pages.layout import page_layout
from opengrader.core.pages.printed import TextLine


def _line(text, y, x=0.1):
    return TextLine(text, (x, y, x + 0.4, y + 0.012))


def test_text_seen_on_two_copies_is_printed_and_one_students_writing_is_not():
    copies = [
        [_line("3. (10 pts) What is the MSB?", 0.5), _line("maybe", 0.55)],
        [_line("3. (10 pts) What is the MSB?", 0.501), _line("yes", 0.56, x=0.6)],
        [_line("3. (1O pts) What is the MSB?", 0.499)],
    ]

    printed = consensus_lines(copies)

    assert [line.text for line in printed] == ["3. (10 pts) What is the MSB?"]


def test_quarter_turns_map_the_page_corners_onto_the_turned_page():
    corner = np.array([0.0, 0.0, 1.0])
    assert np.allclose(turn_homography(1) @ corner, [1.0, 0.0, 1.0])
    assert np.allclose(turn_homography(2) @ corner, [1.0, 1.0, 1.0])
    assert np.allclose(turn_homography(3) @ corner, [0.0, 1.0, 1.0])


def test_a_catalog_survives_a_save_and_load(tmp_path: Path):
    lines = (_line("Name:", 0.1), _line("1. (5 pts) Define a heap.", 0.3))
    group = PageGroup(id="g01", reference=ScanPage(tmp_path / "scan.pdf", 0), reference_turns=2,
                      layout=page_layout(lines, printed_only=True), page_number=1, members=3, copies_read=3,
                      question_types={"q1": "free_response"})
    catalog = PageCatalog(
        groups={"g01": group},
        matches=[PageMatch(ScanPage(tmp_path / "scan.pdf", 0), "g01", np.eye(3), 900),
                 PageMatch(ScanPage(tmp_path / "scan.pdf", 1), None, None)],
    )

    save_catalog(catalog, tmp_path / "catalog")
    loaded = load_catalog(tmp_path / "catalog")

    restored = loaded.groups["g01"]
    assert restored.reference_turns == 2 and restored.page_number == 1
    assert [label.key for label in restored.layout.labels] == ["q1"]
    assert restored.question_types == {"q1": "free_response"}
    assert loaded.matches[1].group is None and loaded.matches[0].inliers == 900


def _numbering(printed: list[int | None], identity: set[int], scan: list[int]) -> list[int | None]:
    from opengrader.core.pages.catalog import _number_pages

    header = (_line("Name:", 0.05),)
    groups = {
        str(i): PageGroup(id=str(i), reference=ScanPage(Path("s.pdf"), i), reference_turns=0,
                          layout=page_layout(header if i in identity else (), printed_only=True), page_number=n)
        for i, n in enumerate(printed)
    }
    _number_pages(groups, [PageMatch(ScanPage(Path("s.pdf"), k), str(g), np.eye(3)) for k, g in enumerate(scan)])
    return [groups[str(i)].page_number for i in range(len(printed))]


def test_an_unnumbered_last_page_follows_the_page_before_it_even_with_a_name_header():
    numbers = _numbering([1, 2, 3, 4, 5, None], identity={0, 1, 2, 3, 4, 5}, scan=[0, 1, 2, 3, 4, 5] * 3)

    assert numbers == [1, 2, 3, 4, 5, 6]


def test_an_unnumbered_first_page_comes_before_page_two():
    numbers = _numbering([None, 2], identity={0}, scan=[0, 1, 0, 1, 0, 1])

    assert numbers == [1, 2]


def test_a_moved_folder_still_finds_its_scans(tmp_path: Path):
    folder = tmp_path / "class"
    (folder / "scans").mkdir(parents=True)
    scan = folder / "scans" / "bulk.pdf"
    scan.write_bytes(b"%PDF-1.4")
    group = PageGroup(id="g01", reference=ScanPage(scan, 0), reference_turns=0, layout=page_layout((), printed_only=True))
    save_catalog(PageCatalog(groups={"g01": group}, matches=[PageMatch(ScanPage(scan, 0), "g01", np.eye(3))]),
                 folder / "split" / ".opengrader-pages")

    moved = tmp_path / "moved-class"
    folder.rename(moved)
    loaded = load_catalog(moved / "split" / ".opengrader-pages")

    assert loaded.groups["g01"].reference.pdf == (moved / "scans" / "bulk.pdf").resolve()
    assert loaded.groups["g01"].reference.pdf.exists()


def test_labels_read_only_on_the_reference_copy_are_printed_but_its_handwriting_is_not():
    reference = [_line("ID:", 0.05), _line("Ann Lee", 0.051, x=0.3), _line("1. (5 pts) Define a heap.", 0.3)]
    others = [[_line("1. (5 pts) Define a heap.", 0.301)], [_line("1. (5 pts) Define a heap.", 0.299), _line("Bob", 0.05, x=0.3)]]

    printed = consensus_lines([reference, *others])

    assert [line.text for line in printed] == ["ID:", "1. (5 pts) Define a heap."]


def test_a_sideways_page_is_turned_upright_even_though_its_vertical_text_can_be_read(monkeypatch):
    from PIL import Image

    from opengrader.core.pages import catalog

    upright = [TextLine("4. (10 pts) Which numbers are even?", (0.1, 0.10, 0.6, 0.115)),
               TextLine("5. (25 pts) Answer all parts.", (0.1, 0.40, 0.6, 0.415))]
    sideways = [TextLine(l.text, (l.box[1], 1 - l.box[2], l.box[3], 1 - l.box[0])) for l in upright]
    def render(page, dpi, *, turns=0):
        return Image.new("L", (850, 1100) if turns % 2 else (1100, 850))

    monkeypatch.setattr(catalog, "render", render)
    monkeypatch.setattr(catalog, "read_lines", lambda image: upright if image.height > image.width else sideways)

    turns, lines = catalog._upright_lines(ScanPage(Path("scan.pdf"), 0))

    assert turns == 1 and lines == upright


def test_an_answer_that_two_of_five_students_wrote_in_the_same_place_is_not_print():
    label = _line("4. (10 pts) Which of these numbers are even?", 0.13)
    copies = [[label, _line("50", 0.36, x=0.35)], [label, _line("50", 0.361, x=0.35)], [label], [label], [label]]

    assert [line.text for line in consensus_lines(copies)] == ["4. (10 pts) Which of these numbers are even?"]


# --- the answer key applied to a catalog -------------------------------------

from opengrader.core.pages.catalog import guide_catalog, scans_need_answer_key  # noqa: E402
from opengrader.core.pages.outline import OutlineItem  # noqa: E402

_KEY = (
    OutlineItem("q1", 1, None, 5.0, "What is the chemical symbol for gold?"),
    OutlineItem("q2", 2, None, 10.0, "The periodic table.", stem=True),
    OutlineItem("q2a", 2, "a", 4.0, "Name a noble gas."),
    OutlineItem("q2b", 2, "b", 6.0, "Which of these is a halogen?", kind="multiple_choice"),
    OutlineItem("q3", 3, None, 10.0, "Explain why ice floats on water."),
)


def _catalog(lines, directory=None) -> PageCatalog:
    page = ScanPage(Path("scan.pdf"), 0)
    group = PageGroup(id="g01", reference=page, reference_turns=0,
                      layout=page_layout(lines, printed_only=True), page_number=1, copies_read=2)
    return PageCatalog(groups={"g01": group}, matches=[PageMatch(page, "g01", np.eye(3), 100)], directory=directory)


_OWN_ASSIGNMENT = [
    _line("1) What is the chemical symbol for gold?", 0.10),
    _line("2) The periodic table.", 0.30),
    _line("2a) Name a noble gas.", 0.35),
    _line("2b) Which of these is a halogen?", 0.50),
]


def test_the_answer_key_gives_a_catalog_its_parts_types_and_what_is_missing():
    catalog = _catalog(_OWN_ASSIGNMENT)

    report = guide_catalog(catalog, (_KEY,))

    layout = catalog.groups["g01"].layout
    assert [label.key for label in layout.labels] == ["q1", "q2", "q2a", "q2b"]
    assert report.guided_pages == 1 and report.found == ("q1", "q2a", "q2b")
    # In the key, on no page: reported, and listed for every submission.
    assert report.missing == ("q3",) and [item.key for item in catalog.missing] == ["q3"]
    assert catalog.groups["g01"].question_types == {"q2b": "multiple_choice"}
    # The parts are new regions, so answers have to be read again.
    assert report.fingerprint


def test_a_key_that_moves_no_region_asks_for_nothing_to_be_read_again():
    key = (
        OutlineItem("q1", 1, None, 5.0, "What is the chemical symbol for gold?"),
        OutlineItem("q2", 2, None, 10.0, "Explain why ice floats on water."),
    )
    lines = [_line("1) What is the chemical symbol for gold?", 0.10), _line("2) Explain why ice floats on water.", 0.40)]

    report = guide_catalog(_catalog(lines), (key,))

    assert report.guided_pages == 1 and report.missing == ()
    assert report.fingerprint == ""
    # Asking twice gives the same answer: the catalog's lines are untouched.
    assert guide_catalog(_catalog(lines), (key,)).fingerprint == ""


def test_scans_with_opengraders_own_labels_do_not_use_the_key():
    catalog = _catalog([_line("1. (5 pts) What is the chemical symbol for gold?", 0.1)])
    before = catalog.groups["g01"].layout

    report = guide_catalog(catalog, (_KEY,))

    assert report.guided_pages == 0 and report.fingerprint == "" and catalog.missing == ()
    assert catalog.groups["g01"].layout is before


def test_only_scans_that_print_no_points_need_an_answer_key(tmp_path):
    from opengrader.core.pages.catalog import CATALOG_DIRNAME

    own, printed, never_split = tmp_path / "own", tmp_path / "printed", tmp_path / "never"
    for folder in (own, printed, never_split):
        folder.mkdir()
    save_catalog(_catalog(_OWN_ASSIGNMENT), own / CATALOG_DIRNAME)
    save_catalog(_catalog([_line("1. (5 pts) Gold?", 0.1)]), printed / CATALOG_DIRNAME)

    assert scans_need_answer_key(own) is True
    assert scans_need_answer_key(printed) is False
    # No catalog to tell from: never a reason to hold a run up.
    assert scans_need_answer_key(never_split) is False


# --- QR codes ---------------------------------------------------------------

_QR_QUESTIONS = [
    {"id": f"q{i}", "points": 5, "prompt": f"Question {i}? " + ("Explain your reasoning in full. " * 12)}
    for i in range(1, 21)
]


def _page_image(pdf: Path, index: int = 0):
    import fitz

    from opengrader.core.pdf_utils import render_page_to_image

    with fitz.open(str(pdf)) as doc:
        image, _, _ = render_page_to_image(doc, index, dpi=150, cache=False)
    return image


def test_a_template_qr_code_is_read_however_the_sheet_was_fed_in(tmp_path: Path) -> None:
    from opengrader.core.pages.catalog import corner_code
    from opengrader.core.pdf.templates import generate_template_pdf

    pdf = tmp_path / "quiz.pdf"
    generate_template_pdf(pdf, "B", _QR_QUESTIONS[:2], "Quiz", qr=True)
    image = _page_image(pdf)

    for angle in (0, 90, 180, 270):
        code = corner_code(image.rotate(angle, expand=True))
        assert code is not None and (code.page, code.version) == (1, "B"), angle


def test_a_page_without_a_qr_code_reads_as_none(tmp_path: Path) -> None:
    from opengrader.core.pages.catalog import corner_code
    from opengrader.core.pdf.templates import generate_template_pdf

    pdf = tmp_path / "plain.pdf"
    generate_template_pdf(pdf, "A", _QR_QUESTIONS[:2], "Quiz")

    assert corner_code(_page_image(pdf)) is None


def test_a_scan_without_qr_codes_stops_being_searched(monkeypatch) -> None:
    from opengrader.core.pages import catalog as catalog_module
    from opengrader.core.qr_codes import OpengraderCode

    calls: list[int] = []
    monkeypatch.setattr(catalog_module, "corner_code", lambda _image: calls.append(1))
    probe = catalog_module._QrProbe()
    for _ in range(20):
        probe.read(None)
    assert len(calls) == catalog_module._QR_GIVE_UP

    # One code found: the scan carries them, and every page is read.
    calls.clear()
    monkeypatch.setattr(catalog_module, "corner_code", lambda _image: calls.append(1) or OpengraderCode(page=1))
    probe = catalog_module._QrProbe()
    for _ in range(20):
        probe.read(None)
    assert len(calls) == 20


def test_a_pages_qr_code_survives_saving_the_catalog(tmp_path: Path) -> None:
    from opengrader.core.pages.catalog import PageCatalog, PageMatch, ScanPage, load_catalog, save_catalog
    from opengrader.core.qr_codes import OpengraderCode

    code = OpengraderCode(student_id="100001", version="A", page=2, total_pages=4)
    catalog = PageCatalog(groups={}, matches=[
        PageMatch(ScanPage(tmp_path / "scan.pdf", 0), None, None, code=code),
        PageMatch(ScanPage(tmp_path / "scan.pdf", 1), None, None),
    ])
    save_catalog(catalog, tmp_path / "pages")

    loaded = load_catalog(tmp_path / "pages")
    assert [m.code for m in loaded.matches] == [code, None]
    assert loaded.qr_total_pages == 4
