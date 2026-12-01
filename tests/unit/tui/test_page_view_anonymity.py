import asyncio
from pathlib import Path

import fitz
import pytest
from PIL import Image
from textual.widgets import Label

from opengrader.core.pdf_utils import REDACTION_RGB
from opengrader.tui.tui import TuiApp
from opengrader.tui.ui.widgets.response_viewer import ResponseViewer

QA = """---
title: Quiz
---

- (10 points) Convert.
  - **Rubric**
    - Correct (+0)
    - Partially Correct (-5)
    - Incorrect (-10)
"""

SUBMISSION = """---
student_name: "Ann Lee"
student_id: "1"
course_code: "CMPE"
assignment_title: "Quiz"
assignment_version: ""
source_pdf: "../split-submissions/student.pdf"
student_score: ""
---

- q1:
  - Question type: Free Response
  - Prompt: Convert.
  - Response image: ![q1 response](responses/q1.png)
  - Source segments: [{"page":1,"bbox":[0.1,0.6,0.7,0.2]}]
  - Response text:
  - Possible points:
  - Points:
  - Analysis:
"""

HEADER_ROW = 150 / 792
WORK_ROW = 600 / 792

async def _settle(pilot) -> None:
    """Let a whole-page render worker finish and its result land."""
    await pilot.pause()
    await pilot.app.workers.wait_for_complete()
    await pilot.pause()



def _ocr_available() -> bool:
    try:
        import pytesseract

        pytesseract.get_tesseract_version()
    except Exception:
        return False
    return True


pytestmark = pytest.mark.skipif(
    not _ocr_available(), reason="requires a Tesseract binary"
)


@pytest.fixture
def workspace(tmp_path: Path):
    (tmp_path / "qa.md").write_text(QA)

    split_dir = tmp_path / "split-submissions"
    split_dir.mkdir()
    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    page.insert_text(fitz.Point(72, 150), "Name: Ann Lee", fontsize=16)
    page.insert_text(fitz.Point(72, 180), "Student ID: 012345678", fontsize=16)
    page.insert_text(fitz.Point(72, 600), "the answer continues here", fontsize=16)
    doc.save(split_dir / "student.pdf")
    doc.close()

    submissions = tmp_path / "student-submissions"
    responses = submissions / "responses"
    responses.mkdir(parents=True)
    (submissions / "student.submission.md").write_text(SUBMISSION)
    Image.new("RGB", (120, 60), "white").save(responses / "q1.png")
    return tmp_path / "qa.md", submissions


def _app(workspace) -> TuiApp:
    qa_file, submissions = workspace
    return TuiApp(qa_file_path=qa_file, submissions_path=submissions)


def _viewer_path(app: TuiApp) -> Path:
    viewer = app.get_grade_screen().query_one("#response-viewer", ResponseViewer)
    return Path(viewer.image_path)


def _row_is_redacted(png: Path, y_fraction: float) -> bool:
    image = Image.open(png).convert("RGB")
    y = int(image.height * y_fraction)
    return all(
        image.getpixel((x, y)) == REDACTION_RGB
        for x in range(0, image.width, 17)
    )


def _caption(app: TuiApp) -> str:
    label = app.get_grade_screen().query_one("#question-page-indicator", Label)
    return str(label.render())


async def _test_anonymous_grading_redacts_the_header(workspace) -> None:
    app = _app(workspace)
    async with app.run_test(size=(140, 45)) as pilot:
        await _settle(pilot)
        await pilot.press("enter")
        await _settle(pilot)
        assert app.workflow_state.teacher_mode is False

        await pilot.press("w")
        await _settle(pilot)

        page = _viewer_path(app)
        assert page.name.endswith("-anon.png")
        assert _row_is_redacted(page, HEADER_ROW) is True
        assert _row_is_redacted(page, WORK_ROW) is False
        assert "identity redacted" in _caption(app)


async def _test_teacher_mode_reveals_the_header(workspace) -> None:
    app = _app(workspace)
    async with app.run_test(size=(140, 45)) as pilot:
        await _settle(pilot)
        await pilot.press("enter")
        await _settle(pilot)
        await pilot.press("w")
        await _settle(pilot)
        anonymous_page = _viewer_path(app)

        await pilot.press("t")
        await _settle(pilot)
        assert app.workflow_state.teacher_mode is True

        revealed = _viewer_path(app)
        assert revealed != anonymous_page
        assert not revealed.name.endswith("-anon.png")
        assert _row_is_redacted(revealed, HEADER_ROW) is False
        assert "identity redacted" not in _caption(app)

        await pilot.press("t")
        await _settle(pilot)
        assert _row_is_redacted(_viewer_path(app), HEADER_ROW) is True


def test_anonymous_grading_redacts_the_header(workspace) -> None:
    asyncio.run(_test_anonymous_grading_redacts_the_header(workspace))


def test_teacher_mode_reveals_the_header(workspace) -> None:
    asyncio.run(_test_teacher_mode_reveals_the_header(workspace))


# -- writing above the Name rule, and a sheet fed in upside down ----------------
# A real scan showed both: the student's name sat on the rule a line above the
# printed "Name" label, out of reach of the header bands, and one sheet came
# through upside down with its Name line at the bottom.


def _hand_font(size: int):
    from PIL import ImageFont

    for path in ("/System/Library/Fonts/Supplemental/Bradley Hand Bold.ttf", "/System/Library/Fonts/Noteworthy.ttc"):
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default(size=size)


WRITING = [((500, 318), "Priya Shah", 46), ((500, 428), "302918475", 40)]
ANSWER = (0.30, 0.62, 0.40, 0.08)  # normalized x, y, w, h of the graded answer


def _sheet(upside_down: bool) -> Image.Image:
    from PIL import ImageDraw, ImageFont

    page = Image.new("RGB", (1274, 1650), "white")
    pen = ImageDraw.Draw(page)
    printed = ImageFont.load_default(size=22)
    pen.text((480, 265), "CS 101: Quiz 5 (A)", fill="black", font=ImageFont.load_default(size=30))
    pen.text((340, 360), "Name", fill="black", font=printed)
    pen.line((480, 384, 910, 384), fill="black", width=2)
    pen.text((340, 462), "Student ID", fill="black", font=printed)
    pen.line((480, 486, 910, 486), fill="black", width=2)
    for xy, text, size in WRITING:
        pen.text(xy, text, fill=(40, 40, 120), font=_hand_font(size))
    pen.text((100, 950), "1. (10 pts) What is 9 plus 6?", fill="black", font=printed)
    pen.text((420, 1050), "fifteen", fill=(40, 40, 120), font=_hand_font(44))
    return page.rotate(180) if upside_down else page


def _writing_boxes(upside_down: bool) -> list[tuple[float, float, float, float]]:
    """Where the handwriting's ink is, as fractions of the page."""
    from PIL import ImageDraw, ImageOps

    boxes = []
    for xy, text, size in WRITING:
        alone = Image.new("L", (1274, 1650), 255)
        ImageDraw.Draw(alone).text(xy, text, fill=0, font=_hand_font(size))
        x0, y0, x1, y1 = ImageOps.invert(alone).getbbox()
        if upside_down:
            x0, y0, x1, y1 = 1274 - x1, 1650 - y1, 1274 - x0, 1650 - y0
        boxes.append((x0 / 1274, y0 / 1650, x1 / 1274, y1 / 1650))
    return boxes


def _all_painted(png: Path, box: tuple[float, float, float, float]) -> bool:
    image = Image.open(png).convert("RGB")
    x0, y0, x1, y1 = box
    region = image.crop((int(x0 * image.width), int(y0 * image.height), int(x1 * image.width) + 1, int(y1 * image.height) + 1))
    return all(color == REDACTION_RGB for _count, color in region.getcolors(10_000_000))


@pytest.mark.parametrize("upside_down", [False, True], ids=["upright", "upside down"])
def test_a_name_written_above_the_rule_is_painted_out(tmp_path: Path, upside_down: bool) -> None:
    from opengrader.core.submissions.page_context import PageContextEntry
    from opengrader.tui.page_render import render_page_context_png

    pdf = tmp_path / "scan.pdf"
    _sheet(upside_down).save(pdf, "PDF", resolution=150)
    x, y, w, h = ANSWER
    answer = (1 - x - w, 1 - y - h, w, h) if upside_down else ANSWER
    entry = PageContextEntry(page_number=1, kind="source", highlights=(answer,))
    dest = tmp_path / "scan-q1-p1-anon.png"

    outcome = render_page_context_png(pdf, entry, dest, redact_identity=True)

    assert outcome.ok and outcome.redacted
    for box in _writing_boxes(upside_down):
        assert _all_painted(dest, box), box
    # The answer being graded is never painted over.
    image = Image.open(dest).convert("RGB")
    ax, ay, aw, ah = answer
    region = image.crop((int(ax * image.width), int(ay * image.height), int((ax + aw) * image.width), int((ay + ah) * image.height)))
    assert not any(color == REDACTION_RGB for _count, color in region.getcolors(10_000_000))


def test_the_students_own_name_is_painted_wherever_it_is_written(tmp_path: Path) -> None:
    from PIL import ImageDraw, ImageFont

    from opengrader.core.submissions.page_context import PageContextEntry
    from opengrader.tui.page_render import render_page_context_png

    page = Image.new("RGB", (1274, 1650), "white")
    ImageDraw.Draw(page).text((300, 1300), "checked by Ann Lee", fill="black", font=ImageFont.load_default(size=40))
    pdf = tmp_path / "scan.pdf"
    page.save(pdf, "PDF", resolution=150)
    entry = PageContextEntry(page_number=1, kind="extra")

    plain = render_page_context_png(pdf, entry, tmp_path / "a-anon.png", redact_identity=True)
    named = render_page_context_png(pdf, entry, tmp_path / "b-anon.png", redact_identity=True, identity=("Ann Lee", "1"))

    assert plain.ok and not plain.redacted  # no label, no roster: nothing to go by
    assert named.ok and named.redacted
