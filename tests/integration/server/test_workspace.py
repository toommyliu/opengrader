from concurrent.futures import ThreadPoolExecutor

from fastapi.testclient import TestClient
import pytest

from opengrader.server.workspace.app import create_app
from unit.server.test_workspace import command, managed


def test_pipeline_publication_reuses_assignment_and_preserves_grades(managed):
    workspace, original, source = managed
    url = f"/api/assignments/{workspace.assignment_id_for_folder(source.parent)}/imports"
    body = {
        "qa_markdown": workspace.assignment_source(original),
        "submissions_dir": str(source.parent.resolve()),
    }
    with TestClient(create_app(workspace.root, process_jobs=False)) as client:
        first = client.post(url, json=body)
        assert first.status_code == 200, first.text
        assignment = first.json()["assignment"]["id"]
        submission = workspace.submissions(assignment)[0].id
        workspace.save_grade(
            assignment,
            submission,
            "q1",
            command(workspace.answer(assignment, submission, "q1")),
        )
        cursor = workspace.info().event_cursor
        extracted = source.read_text()
        source.write_text("invalid output from a later run")
        retried = client.post(url, json=body)
        assert retried.json() == first.json()
        assert workspace.info().event_cursor == cursor
        assert (
            workspace.answer(assignment, submission, "q1").analysis == "Saved feedback"
        )
        assert len(workspace.assignments()) == 2

        (source.parent / "two.submission.md").write_text(
            extracted.replace("Alice", "Bob")
        )
        assert (
            client.post(url, json=body).json()["submission_count"]
            == 2
        )
        assert len(workspace.submissions(assignment)) == 2
        assert (
            workspace.root / ".opengrader/assignments" / assignment / "qa.md"
        ).read_text() == body["qa_markdown"]

        changed_key = {
            **body,
            "qa_markdown": body["qa_markdown"].replace(
                "First question", "Different question"
            ),
        }
        assert client.post(url, json=changed_key).status_code == 409
        assert workspace.assignment_source(assignment) == body["qa_markdown"]


def test_pipeline_can_retry_after_partially_publishing(managed):
    workspace, original, source = managed
    extracted = source.read_text()
    broken = source.parent / "two.submission.md"
    broken.write_text("not a submission")
    url = f"/api/assignments/{workspace.assignment_id_for_folder(source.parent)}/imports"
    body = {
        "qa_markdown": workspace.assignment_source(original),
        "submissions_dir": str(source.parent.resolve()),
    }
    with TestClient(create_app(workspace.root, process_jobs=False)) as client:
        failed = client.post(url, json=body)
        assert failed.status_code == 422, failed.text
        assignment = workspace.assignments()[-1].id
        first = workspace.submissions(assignment)[0].id
        workspace.save_grade(
            assignment, first, "q1", command(workspace.answer(assignment, first, "q1"))
        )
        broken.write_text(extracted)
        retried = client.post(url, json=body)
        assert retried.status_code == 200, retried.text
        assert retried.json()["assignment"]["id"] == assignment
        assert retried.json()["submission_count"] == 2
        assert workspace.submissions(assignment)[0].id == first
        assert workspace.answer(assignment, first, "q1").analysis == "Saved feedback"


def test_api_returns_current_answer_for_conflict_resolution(managed):
    workspace, assignment, _ = managed
    path = f"/api/assignments/{assignment}/submissions/1/answers/q1"
    with TestClient(create_app(workspace.root, process_jobs=False)) as client:
        original = workspace.answer(assignment, 1, "q1")
        request = command(original)
        assert client.put(path, json=request.model_dump(mode="json")).status_code == 200
        result = client.put(path, json=command(original).model_dump(mode="json"))
        assert result.status_code == 409
        assert result.json()["current"]["revision"] == "1"
        assert workspace.history(assignment)[0]["actor"] == "tommy"


def test_terminal_recovers_lost_response_without_saving_twice(managed):
    from opengrader.server.workspace.client import (
        ServiceConnection,
        ServiceError,
        WorkspaceClient,
    )
    from opengrader.tui.data.workspace_provider import WorkspaceProvider

    workspace, assignment, _ = managed
    with TestClient(create_app(workspace.root, process_jobs=False)) as http:

        class Client(WorkspaceClient):
            lose_response = True

            def request(self, method, path, body=None, **kwargs):
                response = http.request(
                    method, path, json=body.model_dump(mode="json") if body else None
                )
                if method == "PUT" and self.lose_response:
                    self.lose_response = False
                    raise ServiceError(0, "Connection dropped after commit")
                assert response.status_code < 400, response.text
                return response.content

        client = Client(
            ServiceConnection(
                root=str(workspace.root),
                url="http://testserver",
                pid=0,
                workspace_id=workspace.info().id,
            )
        )
        provider = WorkspaceProvider(client, workspace.assignments()[0])
        provider.build_question_seeds(student_item_id="s1")
        provider.stage_question_analysis(
            student_item_id="s1", question_id="q1", analysis="Recovered feedback"
        )
        with pytest.raises(ServiceError):
            provider.save_question_grade(
                student_item_id="s1",
                question_id="q1",
                possible_points=10,
                points_awarded=10,
                rubric_labels=("Correct",),
            )
        pending_id = provider.journal.value.answers["1/q1"].pending.request_id
        provider.close()
        resumed = WorkspaceProvider(client, workspace.assignments()[0])
        try:
            seed = resumed.build_question_seeds(student_item_id="s1")[0]
            assert seed.analysis == "Recovered feedback"
            assert (
                resumed.journal.value.answers["1/q1"].pending.request_id == pending_id
            )
            resumed.save_question_grade(
                student_item_id="s1",
                question_id="q1",
                possible_points=10,
                points_awarded=10,
                rubric_labels=("Correct",),
            )
            assert not resumed.journal.value.answers
            assert len(workspace.history(assignment)) == 1
        finally:
            resumed.close()


def test_launchers_share_service_and_events_resume_after_restart(tmp_path):
    from queue import Queue
    import time

    from opengrader.core.workspace.models import Assignment, WorkspaceInfo
    from opengrader.server.assignment_qa import AssignmentInput
    from opengrader.server.workspace.client import WorkspaceClient, ensure_service

    root = tmp_path / "service"
    with ThreadPoolExecutor(max_workers=2) as pool:
        first, second = list(pool.map(ensure_service, [root, root]))
    assert first.pid == second.pid
    client = WorkspaceClient(first)
    cursor = WorkspaceInfo.model_validate_json(
        client.request("GET", "/api/workspace")
    ).event_cursor
    events = Queue()
    stop = client.observe(cursor, events.put)

    def shutdown(connection):
        WorkspaceClient(connection).request("POST", "/api/shutdown")
        deadline = time.monotonic() + 10
        from opengrader.server.client import server_free
        while not server_free() and time.monotonic() < deadline:
            time.sleep(0.05)
        assert server_free()

    active = first
    replay_stop = lambda: None
    try:
        created = Assignment.model_validate_json(
            client.request(
                "POST",
                "/api/assignments",
                AssignmentInput(
                    qa_markdown="- (1 point) Question\n  - **Answer**\n    - Yes\n"
                ),
            )
        )
        event = events.get(timeout=5)
        assert event.assignment_id == created.id
        assert event.kind == "assignment"
        shutdown(first)
        restarted = ensure_service(root)
        active = restarted
        assert restarted.url == first.url
        another = Assignment.model_validate_json(
            WorkspaceClient(restarted).request(
                "POST",
                "/api/assignments",
                AssignmentInput(qa_markdown="- (2 points) Another question\n"),
            )
        )
        resumed = events.get(timeout=5)
        assert resumed.assignment_id == another.id
        assert resumed.cursor > event.cursor
        replayed = Queue()
        replay_stop = WorkspaceClient(restarted).observe(cursor, replayed.put)
        assert replayed.get(timeout=5) == event
    finally:
        stop()
        replay_stop()
        shutdown(active)


def test_workspace_in_use_reports_live_owner(tmp_path):
    import time

    from opengrader.server.workspace.__main__ import serve
    from opengrader.server.workspace.client import (
        WorkspaceClient,
        WorkspaceInUse,
        ensure_service,
    )

    root = tmp_path / "workspace"
    connection = ensure_service(root)
    try:
        with pytest.raises(WorkspaceInUse) as failure:
            serve(root)
        assert str(failure.value) == (
            f"Another process is using this workspace (pid {connection.pid}, {connection.url})."
        )
    finally:
        WorkspaceClient(connection).request("POST", "/api/shutdown")
        deadline = time.monotonic() + 10
        from opengrader.server.client import server_free
        while not server_free() and time.monotonic() < deadline:
            time.sleep(0.05)
        assert server_free()
