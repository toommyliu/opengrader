"""Layout folders: the shared framework and the `regions` job."""

from __future__ import annotations

import io
import json
from dataclasses import replace
from pathlib import Path

import pytest
from click.testing import CliRunner

from opengrader.core.agent import (
    AgentError,
    layout_folders,
    prepare_layout_folder,
    review_layout,
    use_layout,
)
from opengrader.core.agent import layout_regions
from opengrader.core.agent.common import KIND_LAYOUT, read_marker
from opengrader.core.agent.layout import (
    check_proposal,
    delete_layout_folder,
    get_purpose,
    layout_image,
    layout_preview,
    open_layout_folder,
    read_layout,
    read_proposal,
    stale_layout_folders,
    teacher_record,
)
from opengrader.core.agent.layout_regions import set_region
from opengrader.core.agent.mcp import TOOLS, McpServer, serve
from opengrader.core.pipeline_settings import FolderPipelineSettings, load_folder_settings, save_folder_settings
from opengrader.core.region_map import (
    MappedQuestion,
    RegionMapProposal,
    blank_region_map,
    default_region_map_path,
    load_region_map,
)

QA = """---
title: Quiz 1
---

- (10 points) Explain what a loop does.
  - **Correct**
    - repeats code
  - **Rubric**
    - Correct (+0)
    - Partially Correct (-5)
    - Incorrect (-10)
- (5 points) Name one sorting algorithm.
  - **Correct**
    - merge sort
  - **Rubric**
    - Correct (+0)
    - Partially Correct (-2)
    - Incorrect (-5)
"""


def _blank_pdf(path: Path, *, labels: tuple[str, ...] = ("1) Explain what a loop does.", "2) Name one sorting algorithm."), pages: int = 2) -> Path:
    import fitz

    doc = fitz.open()
    for index in range(pages):
        page = doc.new_page(width=612, height=792)
        page.insert_text((72, 90), f"Quiz page {index + 1}", fontsize=14)
        if index == 0:
            for number, label in enumerate(labels):
                page.insert_text((72, 200 + 250 * number), label, fontsize=12)
    doc.save(str(path))
    doc.close()
    return path


@pytest.fixture()
def klass(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    folder = tmp_path / "quiz1"
    folder.mkdir()
    _blank_pdf(folder / "quiz1-blank.pdf")
    (folder / "qa.md").write_text(QA, encoding="utf-8")

    def fake_propose(pdf, **_kwargs):  # noqa: ANN001, ANN003 - no OCR in tests
        base = blank_region_map(pdf)
        return RegionMapProposal(
            replace(
                base,
                questions=(
                    MappedQuestion("q1", 1, 1, (0.08, 0.22, 0.84, 0.28), confidence=0.9),
                    MappedQuestion("q2", 2, 1, (0.08, 0.54, 0.84, 0.28), confidence=0.4),
                ),
            ),
            ("q2 looked unsure",),
        )

    monkeypatch.setattr(layout_regions, "propose_region_map", fake_propose)
    return folder


def _prepare(klass: Path, **options):  # noqa: ANN202
    return prepare_layout_folder("regions", klass, run_as="og-test", **options)


def test_folder_is_beside_the_class_with_marker_record_and_instructions(klass: Path) -> None:
    first = _prepare(klass)
    second = _prepare(klass)
    assert first.path == klass.parent / "quiz1-ai-regions"
    assert second.path == klass.parent / "quiz1-ai-regions-2"
    marker = read_marker(first.path)
    assert marker["kind"] == KIND_LAYOUT and marker["purpose"] == "regions"
    assert marker["folder_id"] == first.folder_id != second.folder_id
    assert str(klass) not in json.dumps(dict(marker))
    record = teacher_record(klass, first.folder_id)
    assert record["template"].endswith("quiz1-blank.pdf") and record["applied_at"] == ""
    text = (first.path / "AGENTS.md").read_text(encoding="utf-8")
    assert "og-test" in text and "{og}" not in text
    assert (first.path / "CLAUDE.md").read_text(encoding="utf-8").strip() == "@AGENTS.md"
    assert (first.path / ".claude" / "settings.json").is_file()
    assert [info.path for info in layout_folders(klass)] == [second.path, first.path]


def test_nothing_from_the_class_is_copied_in(klass: Path) -> None:
    (klass / "submissions").mkdir()
    made = _prepare(klass)
    names = sorted(p.name for p in made.path.rglob("*") if p.is_file())
    assert "qa.md" not in names and not any(n.endswith(".pdf") for n in names)
    assert {"template-p1.png", "template-p2.png", "draft-p1.png", "draft-p2.png", "layout.json", "proposal.json"} <= set(names)


def test_a_real_workspace_is_refused(tmp_path: Path) -> None:
    from opengrader.core.agent import common

    root = tmp_path / "ws"
    (root / ".opengrader").mkdir(parents=True)
    (root / ".opengrader" / "workspace.sqlite3").write_bytes(b"")
    import opengrader.core.class_folder as class_folder

    original = class_folder.is_workspace
    class_folder.is_workspace = lambda folder: True  # type: ignore[assignment]
    try:
        with pytest.raises(AgentError, match="workspace"):
            prepare_layout_folder("regions", root)
    finally:
        class_folder.is_workspace = original  # type: ignore[assignment]
    assert common.WORKSPACE_DATABASE


def test_unknown_purpose_and_failed_prepare_leave_nothing(klass: Path, tmp_path: Path) -> None:
    with pytest.raises(AgentError, match="no layout job"):
        prepare_layout_folder("nonsense", klass)
    with pytest.raises(AgentError, match="not a PDF file"):
        prepare_layout_folder("regions", klass, template=tmp_path / "missing.pdf")
    assert not (klass.parent / "quiz1-ai-regions").exists()


def test_layout_json_lists_pages_questions_and_the_draft(klass: Path) -> None:
    made = _prepare(klass)
    layout = read_layout(made.path)
    assert layout["purpose"] == "regions" and layout["source_pages"] == 2
    files = {p["file"] for p in layout["pages"]}
    assert files == {f"pages/{kind}-p{n}.png" for kind in ("template", "draft") for n in (1, 2)}
    questions = layout["questions"]
    assert [q["id"] for q in questions] == ["q1", "q2"]
    assert questions[0]["points"] == 10 and "loop" in questions[0]["prompt"]
    assert questions[0]["draft"]["boxes"] == [{"page": 1, "box": [0.08, 0.22, 0.92, 0.5]}]
    assert layout["review_reasons"] == ["q2 looked unsure"]
    assert read_proposal(made.path)["questions"]["q1"]["boxes"] == questions[0]["draft"]["boxes"]


def test_a_template_opengrader_printed_is_refused_unless_forced(klass: Path) -> None:
    _blank_pdf(klass / "quiz1-blank.pdf", labels=("1.  (10 pts) Explain.", "2.  (5 pts) Name."))
    with pytest.raises(AgentError, match="made by Opengrader"):
        _prepare(klass)
    assert _prepare(klass, force=True).path.is_dir()


def test_the_scan_is_not_a_blank_template(klass: Path) -> None:
    _blank_pdf(klass / "scan.pdf")
    with pytest.raises(AgentError, match="scan"):
        _prepare(klass, template=klass / "scan.pdf")


def test_no_key_uses_the_drafts_own_questions(klass: Path) -> None:
    (klass / "qa.md").unlink()
    layout = read_layout(_prepare(klass).path)
    assert [q["id"] for q in layout["questions"]] == ["q1", "q2"] and not layout["key_present"]


def test_set_region_replaces_adds_clears_and_refuses_bad_boxes(klass: Path) -> None:
    folder = _prepare(klass).path
    result = set_region(folder, "q1", [0.1, 0.2, 0.9, 0.45])
    assert read_proposal(folder)["questions"]["q1"]["boxes"] == [{"page": 1, "box": [0.1, 0.2, 0.9, 0.45]}]
    assert result.errors == []
    set_region(folder, "q1", [0.1, 0.1, 0.9, 0.5], page=2, add=True)
    assert [b["page"] for b in read_proposal(folder)["questions"]["q1"]["boxes"]] == [1, 2]
    set_region(folder, "q1", [0.1, 0.25, 0.9, 0.45])  # replaces page 1 only, keeps page 2
    assert len(read_proposal(folder)["questions"]["q1"]["boxes"]) == 2
    set_region(folder, "q1", clear=True)
    assert read_proposal(folder)["questions"]["q1"]["boxes"] == []

    before = (folder / "proposal.json").read_text(encoding="utf-8")
    for call, message in (
        (dict(question="q9", box=[0.1, 0.1, 0.5, 0.5]), "unknown question"),
        (dict(question="q2", box=[0.1, 0.1, 0.5, 0.5], page=3), "page 3"),
        (dict(question="q2", box=[0.5, 0.1, 0.1, 0.5]), "upside down"),
        (dict(question="q2", box=[0.1, 0.1, 1.5, 0.5]), "off the page"),
        (dict(question="q2", box=[0.1, 0.1, 0.5]), "four numbers"),
        (dict(question="q2", box=[0.1, 0.1, 0.5, 0.5], page=2), "none on page 2"),
        (dict(question="q2", box=[0.1, 0.6, 0.9, 0.8], add=True), "already has a box"),
    ):
        with pytest.raises(AgentError, match=message):
            set_region(folder, **call)
    assert (folder / "proposal.json").read_text(encoding="utf-8") == before


def test_check_reports_missing_boxes_and_overlaps(klass: Path) -> None:
    folder = _prepare(klass).path
    assert check_proposal(folder).ok
    set_region(folder, "q2", clear=True)
    result = check_proposal(folder)
    assert result.ok and any("q2 has no box" in w for w in result.warnings)
    set_region(folder, "q2", [0.08, 0.22, 0.92, 0.5])
    assert any("overlap" in w.lower() for w in check_proposal(folder).warnings)
    set_region(folder, "q1", clear=True)
    set_region(folder, "q2", clear=True)
    assert not check_proposal(folder).ok  # no questions at all


def test_preview_writes_proposal_pages_and_the_assistant_can_open_them(klass: Path) -> None:
    folder = _prepare(klass).path
    written = layout_preview(folder)
    assert [p.name for p in written] == ["proposal-p1.png", "proposal-p2.png"]
    assert layout_image(folder, "proposal-p1.png").is_file()
    assert layout_image(folder, "pages/template-p1.png").is_file()
    for bad in ("../layout.json", "layout.json", "other.png", "../../etc/passwd"):
        with pytest.raises(AgentError):
            layout_image(folder, bad)


def test_review_and_use_write_a_valid_regions_file_and_the_settings(klass: Path) -> None:
    made = _prepare(klass)
    set_region(made.path, "q1", [0.1, 0.22, 0.9, 0.5])
    review = review_layout(made.path)
    assert any("q1" in line for line in review.lines) and any("Different from Opengrader's own draft: q1" in line for line in review.lines)
    result = use_layout(made.path)
    target = default_region_map_path(klass / "quiz1-blank.pdf")
    saved = load_region_map(target)
    assert [q.question_id for q in saved.questions] == ["q1", "q2"]
    assert saved.questions[0].bbox == (0.1, 0.22, 0.8, 0.28) and saved.questions[0].possible_points == 10
    assert saved.source_sha256 and "next run" in result.message
    settings = load_folder_settings(klass)
    assert settings is not None and settings.use_region_map and not settings.use_template
    assert settings.region_map == str(target)
    record = teacher_record(klass, made.folder_id)
    assert record["applied_at"] and record["deleted_at"]
    assert result.deleted and "The folder with the page pictures was deleted." in result.message
    assert not made.path.exists() and layout_folders(klass) == []


def test_keep_leaves_the_folder_and_a_second_use_still_works(klass: Path) -> None:
    made = _prepare(klass)
    set_region(made.path, "q1", [0.1, 0.22, 0.9, 0.5])
    result = use_layout(made.path, keep=True)
    assert not result.deleted and made.path.is_dir()
    record = teacher_record(klass, made.folder_id)
    assert record["applied_at"] and "deleted_at" not in record
    assert layout_folders(klass)[0].applied_at
    # Its own earlier file, unchanged, is updated without --replace; a changed one is not.
    use_layout(made.path, keep=True)
    target = default_region_map_path(klass / "quiz1-blank.pdf")
    target.write_text(target.read_text(encoding="utf-8") + "\n ", encoding="utf-8")
    with pytest.raises(AgentError, match="--replace"):
        use_layout(made.path, keep=True)
    assert made.path.is_dir()  # a failed apply never deletes
    use_layout(made.path, replace=True)
    assert not made.path.exists()


def test_a_folder_that_cannot_be_deleted_does_not_undo_the_apply(klass: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from opengrader.core.agent import layout as layout_module

    made = _prepare(klass)

    def refuse(*_args, **_kwargs):  # noqa: ANN002, ANN003
        raise PermissionError("read-only")

    monkeypatch.setattr(layout_module.shutil, "rmtree", refuse)
    result = use_layout(made.path)
    assert not result.deleted and made.path.is_dir()
    assert "could not be deleted" in result.message and "still applied" in result.message
    record = teacher_record(klass, made.folder_id)
    assert record["applied_at"] and "deleted_at" not in record
    assert default_region_map_path(klass / "quiz1-blank.pdf").is_file()


def _backdate(klass: Path, folder_id: str, stamp: str, *, applied: str = "") -> None:
    path = klass / ".opengrader" / "agent-layout" / f"{folder_id}.json"
    record = json.loads(path.read_text(encoding="utf-8"))
    record["created_at"] = stamp
    if applied:
        record["applied_at"] = applied
    path.write_text(json.dumps(record), encoding="utf-8")


def test_stale_folders_are_old_unused_and_still_there(klass: Path, tmp_path: Path) -> None:
    from datetime import datetime, timezone

    now = datetime(2026, 11, 25, 12, 0, tzinfo=timezone.utc)
    old = _prepare(klass)
    old_seconds = prepare_layout_folder("regions", klass, run_as="og-test", output=tmp_path / "o2")
    new = prepare_layout_folder("regions", klass, run_as="og-test", output=tmp_path / "o3")
    used = prepare_layout_folder("regions", klass, run_as="og-test", output=tmp_path / "o4")
    gone = prepare_layout_folder("regions", klass, run_as="og-test", output=tmp_path / "o5")
    _backdate(klass, old.folder_id, "2026-11-10T08:00:00.123456+00:00")
    _backdate(klass, old_seconds.folder_id, "2026-11-10T08:00:00+00:00")  # older records: seconds
    _backdate(klass, new.folder_id, "2026-11-20T08:00:00.000001+00:00")
    _backdate(klass, used.folder_id, "2026-11-01T08:00:00+00:00", applied="2026-11-02T08:00:00+00:00")
    _backdate(klass, gone.folder_id, "2026-11-01T08:00:00+00:00")
    import shutil

    shutil.rmtree(gone.path)
    found = {info.folder_id for info in stale_layout_folders(klass, now=now)}
    assert found == {old.folder_id, old_seconds.folder_id}
    assert {i.folder_id for i in stale_layout_folders(klass, now=now, days=3)} == found | {new.folder_id}
    assert stale_layout_folders(klass, now=now, purposes=("split",)) == []




def test_use_refuses_a_foreign_regions_file_and_keeps_other_settings(klass: Path) -> None:
    target = default_region_map_path(klass / "quiz1-blank.pdf")
    target.write_text("{}", encoding="utf-8")
    save_folder_settings(klass, FolderPipelineSettings(use_template=True, blank_template=str(klass / "quiz1-blank.pdf"), use_roster=True))
    made = _prepare(klass)
    with pytest.raises(AgentError, match="already exists"):
        use_layout(made.path)
    assert target.read_text(encoding="utf-8") == "{}"
    use_layout(made.path, replace=True)
    settings = load_folder_settings(klass)
    assert settings.use_region_map and not settings.use_template and settings.use_roster


def test_use_refuses_errors_and_a_changed_template(klass: Path) -> None:
    made = _prepare(klass)
    set_region(made.path, "q1", clear=True)
    set_region(made.path, "q2", clear=True)
    with pytest.raises(AgentError, match="not ready"):
        use_layout(made.path)
    set_region(made.path, "q1", [0.1, 0.2, 0.9, 0.4])
    _blank_pdf(klass / "quiz1-blank.pdf", labels=("1) Different",))
    with pytest.raises(AgentError, match="changed"):
        use_layout(made.path)


def test_delete_only_a_folder_this_class_recorded(klass: Path, tmp_path: Path) -> None:
    made = _prepare(klass)
    stranger = tmp_path / "stranger"
    stranger.mkdir()
    with pytest.raises(AgentError, match="not a layout folder made from this class"):
        delete_layout_folder(stranger, klass)
    assert stranger.is_dir()
    delete_layout_folder(made.path, klass)
    assert not made.path.exists() and layout_folders(klass) == []


def test_class_folder_is_found_from_the_folder_name_or_given(klass: Path, tmp_path: Path) -> None:
    made = _prepare(klass)
    moved = tmp_path / "elsewhere"
    moved.mkdir()
    out = prepare_layout_folder("regions", klass, output=moved)
    assert review_layout(out.path, klass).lines
    with pytest.raises(AgentError, match="class folder"):
        review_layout(out.path)
    assert review_layout(made.path).lines


# -- CLI -------------------------------------------------------------------------


def _run(args: list[str]):  # noqa: ANN202
    from opengrader.cli.agent import command

    return CliRunner().invoke(command, args)


def test_cli_end_to_end(klass: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    prepared = _run(["layout", "prepare", "--regions", str(klass)])
    assert prepared.exit_code == 0, prepared.output
    folder = klass.parent / "quiz1-ai-regions"
    monkeypatch.chdir(folder)
    shown = _run(["layout", "show", "--json"])
    assert json.loads(shown.output)["layout"]["purpose"] == "regions"
    ok = _run(["layout", "region", "--question", "q2", "--box", "0.1,0.55,0.9,0.85"])
    assert ok.exit_code == 0 and "q2: saved" in ok.output
    bad = _run(["layout", "region", "--question", "q2", "--box", "0.9,0.55,0.1,0.85"])
    assert bad.exit_code == 2 and "upside down" in bad.output
    assert _run(["layout", "check"]).exit_code == 0
    assert "proposal-p1.png" in _run(["layout", "preview"]).output
    monkeypatch.chdir(klass)
    review = _run(["layout", "review", str(folder)])
    assert review.exit_code == 0 and "To apply it" in review.output
    used = _run(["layout", "use", str(folder)])
    assert used.exit_code == 0 and "Saved the answer boxes" in used.output
    assert "was deleted" in used.output and not folder.exists()
    assert default_region_map_path(klass / "quiz1-blank.pdf").is_file()


def test_cli_use_keep_leaves_the_folder_for_delete(klass: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    assert _run(["layout", "prepare", "--regions", str(klass)]).exit_code == 0
    folder = klass.parent / "quiz1-ai-regions"
    monkeypatch.chdir(klass)
    used = _run(["layout", "use", str(folder), "--keep"])
    assert used.exit_code == 0 and folder.is_dir() and "was deleted" not in used.output
    assert _run(["layout", "delete", str(folder)]).exit_code == 0 and not folder.exists()


def test_cli_assistant_commands_refuse_outside_a_layout_folder(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    result = _run(["layout", "show"])
    assert result.exit_code == 2 and "not inside an assistant packet" in result.output
    assert "region" in _run(["layout", "--help"]).output
    assert _run(["layout", "prepare", str(tmp_path)]).exit_code == 2


def test_cli_prepare_refuses_an_opengrader_template_in_plain_words(klass: Path) -> None:
    _blank_pdf(klass / "quiz1-blank.pdf", labels=("1.  (10 pts) Explain.",))
    result = _run(["layout", "prepare", "--regions", str(klass)])
    assert result.exit_code == 2 and "made by Opengrader" in result.output
    assert not (klass.parent / "quiz1-ai-regions").exists()


# -- MCP -------------------------------------------------------------------------


def _call(server: McpServer, method: str, params: dict | None = None) -> dict:
    reply = server.handle({"jsonrpc": "2.0", "id": 1, "method": method, **({"params": params} if params else {})})
    return reply  # type: ignore[return-value]


def test_mcp_offers_layout_tools_only_for_a_layout_folder(klass: Path) -> None:
    folder = _prepare(klass).path
    names = {t["name"] for t in _call(McpServer(folder), "tools/list")["result"]["tools"]}
    assert names == {"layout_show", "layout_page", "layout_check", "layout_preview", "layout_region"}
    grading = {t["name"] for t in TOOLS}
    assert not names & grading and "grade" in grading and "layout_show" not in grading


def test_mcp_grading_packet_has_no_layout_tools(tmp_path: Path) -> None:
    from opengrader.core.agent.mcp import tools_for

    packet = tmp_path / "packet"
    (packet / ".opengrader").mkdir(parents=True)
    (packet / ".opengrader" / "agent.json").write_text(json.dumps({"kind": "grading"}), encoding="utf-8")
    assert {t["name"] for t in tools_for(packet)} == {t["name"] for t in TOOLS}


def test_mcp_layout_page_returns_an_image_and_refuses_unlisted_names(klass: Path) -> None:
    folder = _prepare(klass).path
    server = McpServer(folder)
    reply = _call(server, "tools/call", {"name": "layout_page", "arguments": {"page": "template-p1.png"}})
    content = reply["result"]["content"]
    assert content[1]["type"] == "image" and content[1]["mimeType"] == "image/png" and content[1]["data"]
    assert str(folder) not in json.dumps(content)
    refused = _call(server, "tools/call", {"name": "layout_page", "arguments": {"page": "../layout.json"}})
    assert refused["result"]["isError"] is True
    assert _call(server, "tools/call", {"name": "grade", "arguments": {}})["error"]["code"] == -32602


def test_mcp_region_check_and_preview(klass: Path) -> None:
    folder = _prepare(klass).path
    server = McpServer(folder)
    saved = _call(server, "tools/call", {"name": "layout_region", "arguments": {"question": "q1", "box": [0.1, 0.2, 0.9, 0.45]}})
    assert saved["result"]["isError"] is False and json.loads(saved["result"]["content"][0]["text"])["saved"] is True
    bad = _call(server, "tools/call", {"name": "layout_region", "arguments": {"question": "q1", "box": [0.1, 0.2, 0.9, 2]}})
    assert bad["result"]["isError"] is True
    assert json.loads(_call(server, "tools/call", {"name": "layout_check", "arguments": {}})["result"]["content"][0]["text"])["errors"] == []
    images = json.loads(_call(server, "tools/call", {"name": "layout_preview", "arguments": {}})["result"]["content"][0]["text"])["images"]
    assert images == ["proposal-p1.png", "proposal-p2.png"]
    shown = json.loads(_call(server, "tools/call", {"name": "layout_show", "arguments": {}})["result"]["content"][0]["text"])
    assert "proposal-p1.png" in shown["images"]


def test_serve_and_client_instructions_work_for_a_layout_folder(klass: Path) -> None:
    from opengrader.core.agent import client_instructions

    folder = _prepare(klass).path
    out = io.StringIO()
    serve(folder, io.StringIO(json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/list"}) + "\n"), out)
    assert "layout_region" in out.getvalue()
    assert "layout tools" in client_instructions(folder) and str(folder) in client_instructions(folder)
    assert open_layout_folder(folder).purpose == "regions" and get_purpose("regions").name == "regions"
