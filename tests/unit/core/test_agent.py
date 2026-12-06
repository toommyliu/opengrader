from __future__ import annotations

from pathlib import Path

import pytest
from click.testing import CliRunner

from opengrader.cli.agent import ai_readme_command, command as agent_command
from opengrader.core.agent import (
    AgentError,
    find_packet_root,
    load_tasks,
    record_grade,
)
from integration.core.test_agent import QA, _prepare, cls


def test_commands_outside_a_packet_are_refused(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)

    result = CliRunner().invoke(agent_command, ["status"])

    assert result.exit_code == 2
    assert "not inside an assistant packet" in result.output


def test_ai_readme_prints_the_guides() -> None:
    runner = CliRunner()
    assert "privacy boundary" in runner.invoke(ai_readme_command, []).output
    assert "ollama pull" in runner.invoke(ai_readme_command, ["--local"]).output
    assert "Stay in this folder" in runner.invoke(ai_readme_command, ["--packet"]).output


# -- data minimisation, the crop check, the assistant's settings ----------------


def test_no_copy_without_tesseract_unless_asked(cls: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import opengrader.core.agent.packet as packet_module

    def missing() -> None:
        raise AgentError("Tesseract … is not working here")

    monkeypatch.setattr(packet_module, "require_tesseract", missing)

    with pytest.raises(AgentError, match="Tesseract"):
        _prepare(cls)
    assert _prepare(cls, check_crops=False).images_checked == 0


# -- suggestions: the assistant spots a mistake in the key ---------------------


# -- the answer-key workspace --------------------------------------------------


def test_an_answer_key_workspace_holds_the_source_and_never_overwrites_a_key(tmp_path: Path) -> None:
    from opengrader.core.agent import prepare_key_workspace, use_key

    source = tmp_path / "key.md"
    source.write_text("1. What is 2+2? (5 points)\nAnswer: 4\n")
    workspace = prepare_key_workspace(source, run_as="og-test")

    instructions = (workspace.path / "AGENTS.md").read_text()
    assert "og-test" in instructions and "key.md" in instructions
    assert (workspace.path / "qa-format.md").is_file() and (workspace.path / "key.md").is_file()
    assert find_packet_root(workspace.path, kind="answer-key") == workspace.path
    with pytest.raises(AgentError, match="not written"):
        use_key(workspace.path, tmp_path / "class" / "qa.md")

    (workspace.path / "qa.md").write_text(QA)
    target = tmp_path / "class" / "qa.md"
    use_key(workspace.path, target)
    assert target.read_text() == QA
    use_key(workspace.path, target)  # still the key it wrote: no need to ask
    target.write_text(QA.replace("Explain", "Describe"))  # the teacher edits it
    with pytest.raises(AgentError, match="already exists"):
        use_key(workspace.path, target)
    # A rubric without its Incorrect level does not load.
    (workspace.path / "qa.md").write_text("---\ntitle: x\n---\n\n- (5 points) Q\n  - **Rubric**\n    - Correct (+0)\n")
    with pytest.raises(AgentError, match="does not load"):
        use_key(workspace.path, target, replace=True)


def test_grading_commands_refuse_an_answer_key_workspace(tmp_path: Path) -> None:
    from opengrader.core.agent import prepare_key_workspace

    source = tmp_path / "key.md"
    source.write_text("notes")
    workspace = prepare_key_workspace(source)

    with pytest.raises(AgentError, match="answer-key folder"):
        find_packet_root(workspace.path)


# -- the commands --------------------------------------------------------------


def test_the_suggest_accept_and_delete_commands(cls: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    runner = CliRunner()
    packet = _prepare(cls, check_crops=False)
    monkeypatch.chdir(packet.path)

    assert runner.invoke(agent_command, ["check-key", "qa.md"]).exit_code == 0
    made = runner.invoke(agent_command, ["suggest", "q1", "--kind", "rubric", "--message", "two ways to lose points", "--partial", "Vague=-4", "--partial", "Wrong=-6"])
    assert made.exit_code == 0, made.output
    bad = runner.invoke(agent_command, ["suggest", "q1", "--kind", "rubric", "--message", "x", "--partial", "Vague"])
    assert bad.exit_code == 2 and "label=points" in bad.output
    listed = runner.invoke(agent_command, ["suggestions"])
    assert "s1 [open] rubric · q1" in listed.output and "Vague (-4)" in listed.output

    monkeypatch.chdir(cls)
    accepted = runner.invoke(
        agent_command,
        ["accept", "s1", "--incoming", str(packet.path), "--qa-file", str(cls / "qa.md"), "--submissions", str(cls / "submissions")],
    )
    assert accepted.exit_code == 0, accepted.output
    assert "Partially Correct" in (cls / "qa.md").read_text() and "Vague (-4)" in (cls / "qa.md").read_text()

    config = runner.invoke(agent_command, ["mcp-config", "--packet", str(packet.path)])
    assert config.exit_code == 0 and '"mcpServers"' in config.output

    refused = runner.invoke(agent_command, ["delete", "--submissions", str(cls / "submissions"), "--incoming", str(packet.path)])
    assert refused.exit_code == 2 and packet.path.exists()
    deleted = runner.invoke(agent_command, ["delete", "--submissions", str(cls / "submissions"), "--incoming", str(packet.path), "--yes"])
    assert deleted.exit_code == 0 and not packet.path.exists()


def test_check_key_fails_a_key_that_does_not_load(tmp_path: Path) -> None:
    key = tmp_path / "qa.md"
    key.write_text("---\ntitle: x\n---\n\n- (5 points) Q\n  - **Rubric**\n    - Correct (+0)\n")

    result = CliRunner().invoke(agent_command, ["check-key", str(key)])

    assert result.exit_code == 1 and "error: line 5" in result.output


# -- the class folder decides what is offered; rubric copies; key folders --------


def test_the_class_state_says_what_the_folder_is_ready_for(cls: Path, tmp_path: Path) -> None:
    from opengrader.core.agent.class_state import read_class_state

    state = read_class_state(cls)
    assert state.qa_file == cls / "qa.md" and state.submission_count == 1
    assert state.can_grade and state.can_draft_rubrics and not state.needs_key
    assert state.rubric_gaps == 2  # neither question names a partial-credit mistake

    empty = tmp_path / "empty-class"
    empty.mkdir()
    nothing = read_class_state(empty)
    assert nothing.needs_key and not nothing.can_grade and "no answer key yet" in nothing.describe()


def test_a_rubric_copy_holds_only_questions_without_partial_credit_and_grades_nothing(cls: Path) -> None:
    from opengrader.core.agent import suggest

    qa = (cls / "qa.md").read_text().replace(
        "    - Partially Correct (-2)\n", "    - Partially Correct\n      - Sign slip (-2)\n      - No working (-3)\n"
    )
    (cls / "qa.md").write_text(qa)

    packet = _prepare(cls, purpose="rubrics", check_crops=False)

    tasks = load_tasks(packet.path)
    assert {task.question_id for task in tasks} == {"q1"}
    assert "draft rubrics here, you do not grade" in " ".join((packet.path / "AGENTS.md").read_text().split())
    with pytest.raises(AgentError, match="for drafting rubrics"):
        record_grade(packet.path, tasks[0].id, ["Correct"])
    assert suggest(packet.path, question="q1", kind="rubric", message="m", partial=[("Vague", -4.0), ("Wrong", -6.0)]).id == "s1"


def test_no_rubric_copy_when_every_question_has_partial_credit(cls: Path) -> None:
    qa = (cls / "qa.md").read_text()
    qa = qa.replace("    - Partially Correct (-5)\n", "    - Partially Correct\n      - Vague (-4)\n      - Wrong (-6)\n")
    qa = qa.replace("    - Partially Correct (-2)\n", "    - Partially Correct\n      - Sign slip (-2)\n      - No working (-3)\n")
    (cls / "qa.md").write_text(qa)

    with pytest.raises(AgentError, match="already has partial credit"):
        _prepare(cls, purpose="rubrics", check_crops=False)


def test_a_key_folder_for_the_class_sits_beside_it_and_refuses_a_key_naming_a_student(cls: Path) -> None:
    from opengrader.core.agent.answer_key import prepare_key_folder, use_key

    folder = prepare_key_folder(qa_file=cls / "qa.md", class_folder=cls, submissions=cls / "submissions", run_as="og-test")
    assert folder.path == cls.parent.resolve() / "class-ai-answer-key"
    assert "blank answer" in (folder.path / "AGENTS.md").read_text()

    (folder.path / "qa.md").write_text(QA.replace("repeats code", "repeats code again"))
    use_key(folder.path, cls / "qa.md")  # unchanged since the folder was made
    (folder.path / "qa.md").write_text(QA)
    use_key(folder.path, cls / "qa.md")  # the copy it just wrote is its new starting point
    assert (cls / "qa.md").read_text() == QA

    (cls / "qa.md").write_text(QA.replace("Explain", "Ada Lovelace, explain"))
    with pytest.raises(AgentError, match="student's name"):
        prepare_key_folder(qa_file=cls / "qa.md", class_folder=cls, submissions=cls / "submissions")


def test_a_workspace_is_refused_with_a_reason(cls: Path) -> None:
    from opengrader.core.agent.answer_key import prepare_key_folder
    from opengrader.core.agent.class_state import read_class_state

    (cls / ".opengrader").mkdir(exist_ok=True)
    (cls / ".opengrader" / "workspace.sqlite3").write_bytes(b"")

    with pytest.raises(AgentError, match="is a workspace"):
        _prepare(cls, check_crops=False)
    with pytest.raises(AgentError, match="is a workspace"):
        prepare_key_folder(qa_file=cls / "qa.md", class_folder=cls)
    state = read_class_state(cls / "submissions")
    assert state.workspace == cls.resolve()
    assert not (state.needs_key or state.can_grade or state.can_draft_rubrics or state.can_draft_standard_key)
    assert "press A on its assignment list" in state.describe()


def test_page_areas_map_onto_a_crop_cut_from_two_pages() -> None:
    from opengrader.core.agent.crop_redaction import _PageAreas, crop_areas
    from opengrader.core.source_location import QuestionSourceSegment

    # Page 1 has a header box across its top tenth; page 2 has none. The crop
    # stacks the bottom half of page 1 (400 points) on the top quarter of page
    # 2 (200 points) at 2 pixels per point.
    pages = {
        1: _PageAreas(size=(600.0, 800.0), boxes=((0.0, 0.45, 1.0, 0.55),)),
        2: _PageAreas(size=(600.0, 800.0)),
    }
    segments = (
        QuestionSourceSegment(page_number=1, bbox_norm=(0.0, 0.5, 1.0, 0.5)),
        QuestionSourceSegment(page_number=2, bbox_norm=(0.0, 0.0, 1.0, 0.25)),
    )

    [box] = crop_areas(segments, (1200, 1200), pages) or [None]
    assert box == pytest.approx((0.0, 0.0, 1200.0, 80.0))
    # A crop that is not the size its segments say (cut again by hand): not placed.
    assert crop_areas(segments, (900, 1200), pages) is None
    # A page that could not be read: not placed.
    assert crop_areas(segments, (1200, 1200), {1: pages[1], 2: None}) is None
