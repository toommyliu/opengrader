"""Joining two pieces of one paper in a workspace: the class folder's files
are joined and read again, the service republishes the joined file, and the
grades still valid are saved onto it."""

from __future__ import annotations

import uuid
from pathlib import Path

from fastapi.testclient import TestClient

from opengrader.core.grading.edits import GradeEdit
from opengrader.core.workspace.store import Workspace
from opengrader.server.transport import ServiceError
from opengrader.server.workspace.app import create_app
from opengrader.server.workspace.merge import merge_in_workspace
from unit.server.test_workspace_join import cut


class _Client:
    """WorkspaceClient's request(), answered by the service app in-process."""

    def __init__(self, http: TestClient, root: Path) -> None:
        self.http = http
        self.connection = type("Connection", (), {"root": str(root)})()

    def request(self, method, path, body=None, *, timeout: float = 10) -> bytes:  # noqa: ANN001
        response = self.http.request(
            method, path, content=body.model_dump_json() if body else None,
            headers={"Content-Type": "application/json"},
        )
        if response.status_code >= 400:
            raise ServiceError(response.status_code, response.text)
        return response.content


def _grade(store: Workspace, aid: str, sid: int, qid: str, label: str) -> None:
    answer = store.answer(aid, sid, qid)
    store.save_grade(aid, sid, qid, GradeEdit(
        request_id=uuid.uuid4(), expected_context_revision=answer.context_revision,
        expected_revision=answer.revision, rubric_labels=[label], analysis="",
    ))


def test_joining_replaces_both_and_carries_the_valid_grades(cut):
    root, store, aid, ids = cut
    first, second = ids["submission-0001"], ids["submission-0002"]
    _grade(store, aid, first, "q1", "Correct")
    _grade(store, aid, first, "q3", "Incorrect")  # its page was in the other piece
    _grade(store, aid, second, "q3", "Partially Correct")

    with TestClient(create_app(root, process_jobs=False)) as http:
        new_id, result = merge_in_workspace(_Client(http, root), aid, first, second)

    assert result.grades == 2
    remaining = {s.id for s in store.submissions(aid)}
    assert first not in remaining and second not in remaining
    assert new_id in remaining and len(remaining) == 2
    assert store.answer(aid, new_id, "q1").rubric_labels == ("Correct",)
    assert store.answer(aid, new_id, "q3").rubric_labels == ("Partially Correct",)
    assert store.answer(aid, new_id, "q3").points_awarded == 6
    assert store.answer(aid, new_id, "q2").points_awarded is None
    assert not (root / "submissions" / "submission-0002").exists()
