from __future__ import annotations

import json


from opengrader.cli import automated_grading
from opengrader.cli import submission_extractor, submission_splitter
from opengrader.core.pipeline import (
    STAGE_AUTO_GRADE,
    STAGE_DRAFT_RUBRICS,
    STAGE_EXTRACT,
    STAGE_SCAN_CHECK,
    STAGE_SPLIT,
)
from unit.cli.test_run_cli import _exit_status


def test_the_cli_drives_the_real_engine(tmp_path, monkeypatch, capsys) -> None:
    import fitz
    from fastapi.testclient import TestClient

    from opengrader.core.submissions import scan_check as scan_check_module
    from opengrader.core.submissions.scan_check import (
        PageScanFeatures,
        build_scan_report,
    )
    from opengrader.core.workspace.store import Workspace
    from opengrader.server.workspace.app import create_app
    from opengrader.server.workspace.client import ServiceConnection, WorkspaceClient

    scans = tmp_path / "scans"
    scans.mkdir()
    doc = fitz.open()
    doc.new_page(width=612, height=792).insert_text((72, 100), "hello")
    doc.save(str(scans / "submission-0001.pdf"))
    doc.close()

    monkeypatch.setattr(
        scan_check_module,
        "analyze_scan_pdf",
        lambda *_a, **_k: build_scan_report([PageScanFeatures(page=1)], source="s.pdf"),
    )
    monkeypatch.setattr(submission_splitter, "run_cli", lambda *a, **k: None)

    submissions = tmp_path / "cohort" / "submissions" / "submission-0001"

    def fake_extract(argv, **_kwargs):
        submissions.mkdir(parents=True, exist_ok=True)
        (submissions / "submission-0001.submission.md").write_text(
            "---\nstudent_name: Student\nstudent_id: '123'\n"
            f"source_pdf: {scans / 'submission-0001.pdf'}\n---\n"
            "- q1:\n  - Response text: 4\n  - Possible points: 2\n",
            encoding="utf-8",
        )

    monkeypatch.setattr(submission_extractor, "run_cli", fake_extract)
    monkeypatch.setattr(automated_grading, "run_cli", lambda *a, **k: None)

    qa = tmp_path / "qa.md"
    qa.write_text("- (2 points) Two plus two?\n  - **Answer**\n    - 4\n")
    workspace = Workspace.create(tmp_path / "workspace")
    connection = ServiceConnection(
        root=str(workspace.root),
        url="http://testserver",
        pid=0,
        workspace_id=workspace.info().id,
    )

    def attach(root):
        assert root == workspace.root
        return connection

    monkeypatch.setattr("opengrader.server.workspace.client.ensure_service", attach)
    with TestClient(create_app(workspace.root, process_jobs=False)) as client:

        def request(self, method, path, body=None, **kwargs):
            response = client.request(
                method, path, json=body.model_dump() if body else None
            )
            response.raise_for_status()
            return response.content

        monkeypatch.setattr(WorkspaceClient, "request", request)
        code = _exit_status(
            [
                "--scan",
                str(scans),
                "--out",
                str(tmp_path / "cohort"),
                "--qa",
                str(qa),
                "--no-auto-grade",
                "--workspace",
                str(workspace.root),
                "--json",
            ]
        )
    assert code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["ok"] is True
    assert payload["submission_count"] == 1
    assert {stage["stage"]: stage["status"] for stage in payload["stages"]} == {
        STAGE_SCAN_CHECK: "ran",
        STAGE_SPLIT: "skipped",
        STAGE_EXTRACT: "ran",
        STAGE_DRAFT_RUBRICS: "skipped",
        STAGE_AUTO_GRADE: "skipped",
        "publish": "ran",
    }
    assert payload["workspace"] == str(workspace.root)
    assignment = payload["assignment_id"]
    assert workspace.assignments()[0].id == assignment
    assert workspace.answer(assignment, 1, "q1").response_text == "4"
    document = workspace.document(assignment, 1)
    assert (
        workspace.asset(document.source_pdf).read_bytes()
        == (scans / "submission-0001.pdf").read_bytes()
    )
    assert (tmp_path / "cohort" / ".opengrader" / "run-ledger.jsonl").exists()


# ---------------------------------------------------------------------------
# --yes-send-to-cloud / the interactive and non-interactive confirmation gate
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# The egress summary in the human report and in --json
# ---------------------------------------------------------------------------
