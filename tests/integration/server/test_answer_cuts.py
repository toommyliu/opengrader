"""A class folder open in the browser: an answer's crop placed by hand
reaches its file first, then the grading page."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from opengrader.core.pages.freeform import read_regions
from opengrader.core.submissions.student_file import load_student_submission_markdown
from opengrader.core.workspace.folder_session import start_folder_session
from opengrader.core.workspace.intake import publish_pipeline
from opengrader.core.workspace.models import AssignmentInputs, PipelineOutput
from opengrader.core.workspace.store import Workspace
from opengrader.server.workspace.app import create_app


@pytest.fixture
def quiz(tmp_path: Path, copy_cs146_sample):
    root = tmp_path / "quiz"
    copy_cs146_sample(root)
    store = Workspace.create(root)
    published = publish_pipeline(
        store,
        store.assignment_id_for_folder(root),
        PipelineOutput(
            qa_markdown=(root / "qa.md").read_text(encoding="utf-8"),
            submissions_dir=str((root / "student-submissions").resolve()),
        ),
    )
    aid = published.assignment.id
    store.save_assignment_inputs(
        AssignmentInputs(id=aid, folder=".", scan="", output=".", submissions="student-submissions", qa="qa.md")
    )
    first = store.submissions(aid)[0].id
    return {"root": root, "store": store, "aid": aid, "sid": first}


@pytest.fixture
def session(quiz):
    start_folder_session(quiz["root"], quiz["aid"])
    with TestClient(create_app(quiz["root"], process_jobs=False)) as client:
        yield {**quiz, "client": client}


def _url(ctx, tail: str) -> str:
    return f"/api/assignments/{ctx['aid']}/submissions/{ctx['sid']}/{tail}"


def _file(ctx) -> Path:
    from opengrader.core.workspace.folder_session import submission_file

    return submission_file(ctx["store"], ctx["aid"], ctx["sid"])


def test_the_cuts_and_pages_of_a_paper_are_shown(session) -> None:
    cuts = session["client"].get(_url(session, "cuts"))
    assert cuts.status_code == 200, cuts.text
    body = cuts.json()
    assert body["page_count"] >= 1
    assert body["questions"] and all(q["found"] for q in body["questions"])

    page = session["client"].get(_url(session, "pages/1"))
    assert page.status_code == 200 and page.headers["content-type"] == "image/png"
    assert page.content.startswith(b"\x89PNG")
    assert session["client"].get(_url(session, "pages/99")).status_code == 404


def test_placing_an_answer_writes_the_file_then_shows_the_new_crop(session) -> None:
    client = session["client"]
    question = client.get(_url(session, "cuts")).json()["questions"][0]["question_id"]
    before = client.get(_url(session, f"answers/{question}")).json()

    saved = client.put(
        _url(session, f"questions/{question}/cut"),
        json={"segments": [{"page": 1, "box": [0.05, 0.4, 0.95, 0.6]}]},
    )
    assert saved.status_code == 200, saved.text
    placed = next(q for q in saved.json()["questions"] if q["question_id"] == question)
    assert placed["by"] == "person" and placed["segments"][0]["box"][1] == pytest.approx(0.4)

    # The file first: it says where the crop comes from now.
    document = load_student_submission_markdown(_file(session))
    segment = next(q for q in document.questions if q.question_id == question).source_segments[0]
    assert (segment.page_number, round(segment.bbox_norm[1], 2)) == (1, 0.4)
    assert read_regions(_file(session).parent)["questions"][question]["by"] == "person"

    # Then the grading page: a new image, no stale reading, the grade kept.
    after = client.get(_url(session, f"answers/{question}")).json()
    assert after["response_image_url"] != before["response_image_url"]
    assert after["response_text"] == ""
    assert after["points_awarded"] == before["points_awarded"]
    assert client.get(after["response_image_url"]).status_code == 200


def test_a_cut_that_cannot_be_made_is_explained(session) -> None:
    client = session["client"]
    question = client.get(_url(session, "cuts")).json()["questions"][0]["question_id"]
    off_paper = client.put(
        _url(session, f"questions/{question}/cut"),
        json={"segments": [{"page": 40, "box": [0, 0, 1, 1]}]},
    )
    assert off_paper.status_code == 422 and "page 40" in off_paper.json()["detail"]
    tiny = client.put(
        _url(session, f"questions/{question}/cut"),
        json={"segments": [{"page": 1, "box": [0.5, 0.5, 0.501, 0.501]}]},
    )
    assert tiny.status_code == 422
    assert client.put(_url(session, "questions/q99/cut"), json={"segments": [{"page": 1, "box": [0, 0, 1, 1]}]}).status_code == 422


def test_outside_a_folder_session_the_crops_belong_to_the_outline(quiz) -> None:
    with TestClient(create_app(quiz["root"], process_jobs=False)) as client:
        response = client.get(_url(quiz, "cuts"))
    assert response.status_code == 409
    assert "outline" in response.json()["detail"]
