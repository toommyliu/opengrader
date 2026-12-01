"""A paper written on the student's own pages, open from classic in the
browser: a crop whose number was not found is flagged, and drawing where
the answer is moves it — into the file first, then onto the page."""

from __future__ import annotations

import socket
from pathlib import Path
from threading import Thread
from time import monotonic, sleep

import pymupdf
import pytest
import uvicorn
from playwright.sync_api import expect

from opengrader.core.pages.freeform import Marker, layout_questions, read_regions, regions_payload, write_regions
from opengrader.core.pages.outline import OutlineItem
from opengrader.core.submissions.student_file import (
    StudentSubmissionDocument,
    StudentSubmissionQuestion,
    load_student_submission_markdown,
    render_student_submission_markdown,
)
from opengrader.core.workspace.folder_session import start_folder_session
from opengrader.core.workspace.intake import publish_pipeline
from opengrader.core.workspace.models import AssignmentInputs, CourseDetails, PipelineOutput
from opengrader.core.workspace.store import Workspace
from opengrader.server.app import create_app
from opengrader.server.settings import ServerSettings

QA = """---
title: Handwritten quiz
---
- (5 points) First question.
- (5 points) Second question.
- (5 points) Third question.
"""


def _class_folder(root: Path) -> Path:
    """A student's two handwritten pages, read by their numbers: 1 and 3
    were found, 2 was not (it shows the pages between them)."""
    pdf = root / "student-pdfs" / "smithjohn_1001_501.pdf"
    pdf.parent.mkdir(parents=True)
    with pymupdf.open() as document:
        for number, lines in ((1, ["1. first answer", "", "", "second answer here"]), (2, ["3. third answer"])):
            page = document.new_page()
            for index, line in enumerate(lines):
                page.insert_text((72, 100 + index * 120), line, fontsize=20)
        document.save(pdf)

    items = [OutlineItem(f"q{n}", n, None, 5.0, f"Question {n}") for n in (1, 2, 3)]
    markers = [Marker(1, 0.1, 0.1, 1, None, "1.", 1.0), Marker(2, 0.1, 0.1, 3, None, "3.", 1.0)]
    layout = layout_questions(markers, items, page_count=2)
    folder = root / "submissions" / pdf.stem
    folder.mkdir(parents=True)
    (folder / "responses").mkdir()
    from opengrader.core.pages.freeform import crop_segments, render_pages

    images = render_pages(pdf, 100)
    questions = []
    for question in layout.questions:
        crop_segments(images, question.segments).save(folder / "responses" / f"{question.key}.png")
        questions.append(
            StudentSubmissionQuestion(
                question_id=question.key,
                prompt=f"Question {question.key[1:]}",
                possible_points=5.0,
                response_image_path=f"responses/{question.key}.png",
                response_text="",
                points_awarded=3.0 if question.key == "q2" else None,
            )
        )
    document = StudentSubmissionDocument(
        student_name="John Smith",
        student_id="900000001",
        course_code=None,
        assignment_title="Handwritten quiz",
        assignment_version=None,
        source_pdf=f"../../student-pdfs/{pdf.name}",
        questions=questions,
        scan_warnings=tuple(layout.warnings),
    )
    (folder / f"{pdf.stem}.submission.md").write_text(
        render_student_submission_markdown(document), encoding="utf-8"
    )
    write_regions(folder, regions_payload(layout))
    (root / "qa.md").write_text(QA, encoding="utf-8")
    return folder


@pytest.fixture
def folder_session_app(tmp_path, monkeypatch):
    dist = Path(__file__).resolve().parents[1] / "src/opengrader/web/dist"
    if not (dist / "index.html").is_file():
        pytest.fail("Build the website first: npm --prefix src/opengrader/web run build")
    home = tmp_path / "server"
    monkeypatch.setenv("OPENGRADER_SERVER_HOME", str(home))
    root = tmp_path / "quiz"
    paper = _class_folder(root)
    store = Workspace.create(root)
    published = publish_pipeline(
        store,
        store.assignment_id_for_folder(root),
        PipelineOutput(qa_markdown=QA, submissions_dir=str((root / "submissions").resolve())),
    )
    aid = published.assignment.id
    store.save_assignment_inputs(
        AssignmentInputs(id=aid, folder=".", scan="", output=".", submissions="submissions", qa="qa.md")
    )
    start_folder_session(root, aid)

    app = create_app(
        home, web_dist=dist, process_jobs=False, settings=ServerSettings(_env_file=None, auth_enabled=False)
    )
    registered = app.state.registry.register(root, CourseDetails(number="HAND101"))
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
        app.state.workspaces.base_url = f"http://127.0.0.1:{port}"
        server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
        thread = Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
        thread.start()
        try:
            deadline = monotonic() + 15
            while not server.started:
                if not thread.is_alive() or monotonic() >= deadline:
                    pytest.fail("The isolated browser test server did not start")
                sleep(0.01)
            course = f"http://127.0.0.1:{port}/courses/{registered.id}"
            yield {"course": course, "aid": aid, "paper": paper}
        finally:
            server.should_exit = True
            thread.join(timeout=10)


def test_a_flagged_answer_is_drawn_where_it_is(page, folder_session_app) -> None:
    ctx = folder_session_app
    page.goto(f"{ctx['course']}/assignments/{ctx['aid']}/grade?submission=1&question=q2")

    flag = page.get_by_role("alert").filter(has_text="Question 2’s number was not found")
    expect(flag).to_be_visible()
    crop = page.get_by_role("img").filter(has_not_text="Page").first
    before = page.locator("img[src*='/api/assets/']").first.get_attribute("src")

    flag.get_by_role("button", name="Mark where the answer is").click()
    sheet = page.get_by_role("dialog")
    expect(sheet.get_by_role("heading", name="Where is the answer to Question 2?")).to_be_visible()
    image = sheet.get_by_role("img", name="Page 1 of the student’s submission")
    expect(image).to_be_visible()
    image.evaluate("img => img.decode()")

    box = image.bounding_box()
    page.mouse.move(box["x"] + box["width"] * 0.05, box["y"] + box["height"] * 0.35)
    page.mouse.down()
    page.mouse.move(box["x"] + box["width"] * 0.6, box["y"] + box["height"] * 0.45, steps=5)
    page.mouse.up()
    sheet.get_by_role("button", name="Use this box").click()

    expect(sheet).to_be_hidden()
    expect(flag).to_be_hidden()
    expect(page.get_by_role("button", name="Fix where this answer is")).to_be_visible()
    expect(page.locator("img[src*='/api/assets/']").first).not_to_have_attribute("src", before or "")
    assert crop is not None

    # The file is the truth: it says a person placed it, the grade is kept,
    # and the automatic cut of question 1 now ends where question 2 begins.
    regions = read_regions(ctx["paper"])["questions"]
    assert regions["q2"]["by"] == "person"
    (segment,) = regions["q2"]["segments"]
    assert segment["page"] == 1 and 0.3 < segment["box"][1] < 0.4
    assert regions["q1"]["segments"][-1]["box"][3] == pytest.approx(segment["box"][1])
    document = load_student_submission_markdown(next(ctx["paper"].glob("*.submission.md")))
    assert next(q for q in document.questions if q.question_id == "q2").points_awarded == 3.0
    assert document.scan_warnings == ()
