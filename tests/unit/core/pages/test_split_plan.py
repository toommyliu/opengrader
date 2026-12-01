from __future__ import annotations

import json
from pathlib import Path

import pytest

from opengrader.core.pages.split_plan import (
    SPLIT_PLAN_FILENAME,
    SplitPlan,
    clear_split_plan,
    describe_plan,
    load_plan_file,
    paper_ranges,
    plan_digest,
    plan_for,
    plan_path,
    read_split_plan,
    scan_digest,
    validate_starts,
    write_split_plan,
)
from opengrader.core.submissions.manifest import file_fingerprint


def _scan(path: Path, text: bytes = b"%PDF-1.4 scan\n") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text)
    return path


def _plan(scan: Path, starts=(1, 7, 12), pages: int = 18, **kwargs) -> SplitPlan:
    return SplitPlan(scan.name, scan_digest(scan), pages, tuple(starts), **kwargs)


def test_good_starts_have_no_errors() -> None:
    assert validate_starts([1, 7, 12], 18) == []
    assert validate_starts((1,), 1) == []


@pytest.mark.parametrize(
    ("starts", "pages", "words"),
    [
        ([2, 7], 18, "first paper must start on page 1"),
        ([1, 7, 7], 18, "no repeats"),
        ([1, 9, 7], 18, "check page(s) 7"),
        ([1, 19], 18, "not in the scan, which has 18 page(s)"),
        ([], 18, "No paper starts"),
        ([1, "7"], 18, "whole page number"),
        ([True, 7], 18, "whole page number"),
        ([1], 0, "no pages"),
    ],
)
def test_bad_starts_are_explained_in_plain_words(starts, pages, words) -> None:
    errors = validate_starts(starts, pages)
    assert errors and words in " ".join(errors)


def test_the_plan_lives_beside_the_run_ledger_one_file_per_section(tmp_path) -> None:
    assert plan_path(tmp_path) == tmp_path / ".opengrader" / SPLIT_PLAN_FILENAME
    assert plan_path(tmp_path, "Section 01") == tmp_path / ".opengrader" / "split-plan-section-01.json"


def test_the_digest_is_the_manifests_content_hash(tmp_path) -> None:
    scan = _scan(tmp_path / "bundle.pdf")
    assert scan_digest(scan) == file_fingerprint(scan) != ""


def test_a_written_plan_reads_back_with_a_time(tmp_path) -> None:
    scan = _scan(tmp_path / "bundle.pdf")
    written = write_split_plan(tmp_path, _plan(scan, note="page 7 has a name box"))

    plan = read_split_plan(tmp_path)
    assert written == plan_path(tmp_path)
    assert plan is not None and plan.starts == (1, 7, 12) and plan.note == "page 7 has a name box"
    assert plan.created_at and plan.by == "assistant"
    assert json.loads(written.read_text())["format"] == 1


def test_an_invalid_plan_is_never_written(tmp_path) -> None:
    scan = _scan(tmp_path / "bundle.pdf")
    with pytest.raises(ValueError, match="page 1"):
        write_split_plan(tmp_path, _plan(scan, starts=(3, 7)))
    with pytest.raises(ValueError, match="which scan"):
        write_split_plan(tmp_path, SplitPlan("bundle.pdf", "", 18, (1, 7)))
    assert not plan_path(tmp_path).exists()


@pytest.mark.parametrize(
    "text",
    ["{not json", "[]", json.dumps({"starts": [1, 7]}), json.dumps(
        {"scan_sha256": "ab", "page_count": 10, "starts": [2, 7]}), json.dumps(
        {"format": 99, "scan_sha256": "ab", "page_count": 10, "starts": [1, 7]})],
)
def test_a_malformed_plan_reads_as_no_plan_and_never_blocks(tmp_path, text) -> None:
    path = plan_path(tmp_path)
    path.parent.mkdir(parents=True)
    path.write_text(text)

    assert read_split_plan(tmp_path) is None
    with pytest.raises(ValueError):
        load_plan_file(path)
    plan, reason = plan_for(tmp_path, _scan(tmp_path / "bundle.pdf"))
    assert plan is None and "could not be read" in reason


def test_a_plan_is_used_only_for_the_scan_it_was_made_for(tmp_path) -> None:
    scan = _scan(tmp_path / "bundle.pdf")
    write_split_plan(tmp_path, _plan(scan))

    plan, reason = plan_for(tmp_path, scan)
    assert plan is not None and reason == ""

    _scan(scan, b"%PDF-1.4 scanned again\n")
    plan, reason = plan_for(tmp_path, scan)
    assert plan is None
    assert "was made for bundle.pdf" in reason and "not used" in reason


def test_no_plan_is_no_plan_and_no_reason(tmp_path) -> None:
    assert plan_for(tmp_path, _scan(tmp_path / "bundle.pdf")) == (None, "")


def test_section_plans_are_kept_apart(tmp_path) -> None:
    scan = _scan(tmp_path / "section-01.pdf")
    write_split_plan(tmp_path, _plan(scan), section="Section 01")

    assert plan_for(tmp_path, scan) == (None, "")
    assert plan_for(tmp_path, scan, section="Section 01")[0] is not None
    clear_split_plan(tmp_path, section="Section 01")
    assert plan_for(tmp_path, scan, section="Section 01") == (None, "")
    clear_split_plan(tmp_path)  # nothing there: no error


def test_papers_are_described_page_range_by_page_range(tmp_path) -> None:
    plan = _plan(_scan(tmp_path / "bundle.pdf"), starts=(1, 7, 12, 18), pages=18)
    assert paper_ranges(plan) == [(1, 6), (7, 11), (12, 17), (18, 18)]
    assert describe_plan(plan) == [
        "Paper 1: scan pages 1–6",
        "Paper 2: scan pages 7–11",
        "Paper 3: scan pages 12–17",
        "Paper 4: scan page 18",
    ]


def test_only_the_scan_and_the_starts_decide_the_cut(tmp_path) -> None:
    scan = _scan(tmp_path / "bundle.pdf")
    plan = _plan(scan)
    assert plan_digest(plan) == plan_digest(_plan(scan, note="reworded", by="teacher"))
    assert plan_digest(plan) != plan_digest(_plan(scan, starts=(1, 6, 12)))
