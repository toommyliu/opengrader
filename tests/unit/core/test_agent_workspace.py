"""The AI assistant on a workspace assignment: a copy made from the database,
merged back through the service as a grader account of its own."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from opengrader.core.agent import AgentError, load_tasks, suggest
from opengrader.core.agent.workspace import (
    accept_workspace_suggestion,
    agent_folder,
    delete_workspace_packet,
    list_workspace_packets,
    plan_workspace_apply,
    read_assignment,
    require_workspace,
    resolve_assignment,
)
from integration.core.test_agent_workspace import QA, _all_text, _prepare, _teacher_grades, ws


def test_a_copy_of_a_workspace_assignment_carries_no_identity_and_only_open_work(ws) -> None:  # noqa: ANN001
    packet = _prepare(ws)

    text = _all_text(packet.path)
    assert "Ada" not in text and "Lovelace" not in text and "123456789" not in text
    assert "upside down" not in text
    assert not list(packet.path.rglob("*.pdf")) and not list(packet.path.rglob("name.png"))
    assert [task.question_id for task in load_tasks(packet.path)] == ["q1"]
    assert list(packet.path.rglob("q1.png")), "the answer image goes in"
    # The key stays in the workspace; the scratch copy with names does not.
    assert packet.key_path.parent == agent_folder(ws["root"].resolve(), ws["aid"]) / ".opengrader" / "handoff"
    assert not [p for p in agent_folder(ws["root"], ws["aid"]).iterdir() if p.name.startswith(".copying-")]
    assert list_workspace_packets(ws["root"], ws["aid"]) == [packet.path]
    # The assistant is fenced off the whole workspace, not only one folder.
    settings = json.loads((packet.path / ".claude" / "settings.json").read_text())
    assert str(ws["root"].resolve()) in settings["sandbox"]["filesystem"]["denyRead"]


def test_a_copy_from_another_assignment_is_refused(ws, tmp_path: Path) -> None:  # noqa: ANN001
    packet = _prepare(ws)
    other = ws["workspace"].create_assignment(QA.replace("Quiz 1", "Quiz 2"))

    with pytest.raises(AgentError, match="not made from this assignment"):
        plan_workspace_apply(ws["root"], other.id, packet.path)
    with pytest.raises(AgentError, match="not an assistant copy"):
        delete_workspace_packet(packet.path, ws["root"], other.id)
    delete_workspace_packet(packet.path, ws["root"], ws["aid"])
    assert not packet.path.exists()


def test_a_rubric_fix_is_refused_over_a_grade_that_uses_a_dropped_option(ws) -> None:  # noqa: ANN001
    packet = _prepare(ws)
    _teacher_grades(ws, "q1", "Partially Correct")
    made = suggest(
        packet.path, question="q1", kind="rubric", message="Two mistakes",
        partial=[("Off by one", -2), ("No base case", -8)],
    )

    with pytest.raises(AgentError, match="Partially Correct"):
        accept_workspace_suggestion(
            packet.path, made.id, root=ws["root"], assignment_id=ws["aid"], request=ws["request"], key_file="leave"
        )
    assert ws["workspace"].assignment_source(ws["aid"]) == QA


def test_the_assignment_state_decides_which_jobs_are_offered(ws) -> None:  # noqa: ANN001
    state = read_assignment(ws["root"], ws["aid"])
    assert state.title == "Quiz 1" and state.submission_count == 1
    # "Partially Correct" alone names no mistake: partial credit can be drafted.
    assert state.can_grade and not state.needs_key and state.can_draft_rubrics and state.rubric_gaps == 2
    assert resolve_assignment(ws["root"]) == ws["aid"]
    assert resolve_assignment(ws["root"], "quiz 1") == ws["aid"]


def test_a_class_folder_open_in_the_browser_stays_a_class_folder(tmp_path: Path) -> None:
    from opengrader.core.agent.common import refuse_workspace

    folder = tmp_path / "class"
    (folder / ".opengrader").mkdir(parents=True)
    (folder / ".opengrader" / "workspace.sqlite3").write_bytes(b"")
    (folder / ".opengrader" / "folder-session.json").write_text("{}")

    refuse_workspace(folder / "submissions")  # its files are the truth: allowed
    with pytest.raises(AgentError, match="open in the browser"):
        require_workspace(folder)
