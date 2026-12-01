"""Where each paper starts in a scan, decided by someone other than the splitter.

Page matching (`pages/split.py`) finds where each student's paper starts by
the page numbers printed on it. Some scans can't show that (no numbers, or
too few read), and some cuts come out wrong. A **split plan** is the answer
given instead: the scan pages where each paper starts, e.g. ``(1, 7, 12)``
for papers on pages 1–6, 7–11 and 12 to the end. Who chose it does not
matter here (the teacher's AI assistant proposes one through a layout
folder, `core/agent/layout.py`; a person could write one too) — it only
takes effect once accepted, i.e. written by `write_split_plan`.

Where it lives
--------------
``<class folder>/.opengrader/split-plan.json``, where the class folder is
the pipeline's ``PipelineRequest.output_dir`` — the folder whose
``.opengrader/`` holds ``run-ledger.jsonl`` and ``pipeline-settings.json``.
With one scan per class section (`pipeline.section_requests`) each section
has its own plan, ``split-plan-<section slug>.json`` (the slug is
`pipeline.section_slug`, the same name the section's split folder has).

Page numbers are 1-based pages of **the PDF the split stage cuts**
(`pipeline.split_input_pdf`): the scan file itself. The splitter may cut an
upright copy of it, but that copy only turns pages, never moves or drops
one, so the numbering is the same.

Safety
------
A plan records the SHA-256 of the scan it was made for. `plan_for` returns
it only for that exact file: a scan replaced or re-scanned since makes the
plan stale, and a stale plan is reported and ignored, never applied to
pages it was not made for. A malformed or invalid plan file reads as no
plan at all, so a broken file never blocks a run.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, replace
from pathlib import Path

SPLIT_PLAN_FILENAME = "split-plan.json"
# Bumped only for a change an older Opengrader would misread.
SPLIT_PLAN_FORMAT = 1
_STATE_DIRNAME = ".opengrader"


@dataclass(frozen=True)
class SplitPlan:
    # The scan's file name, for messages only: the hash is what is checked.
    scan_name: str
    scan_sha256: str
    page_count: int
    # 1-based scan pages where each paper starts, first one always 1.
    starts: tuple[int, ...]
    by: str = "assistant"
    note: str = ""
    created_at: str = ""


def plan_path(class_folder: str | Path, section: str = "") -> Path:
    """Where the accepted plan for this class folder (or one of its section
    scans) is kept. See the module docstring for which folder that is."""
    name = SPLIT_PLAN_FILENAME
    if section:
        from opengrader.core.pipeline import section_slug

        name = f"split-plan-{section_slug(section)}.json"
    return Path(class_folder) / _STATE_DIRNAME / name


def validate_starts(starts, page_count: int) -> list[str]:
    """What is wrong with these paper starts, in plain words; [] when fine."""
    try:
        count = int(page_count)
    except (TypeError, ValueError):
        return ["The scan's page count is not a number."]
    if count < 1:
        return ["The scan has no pages."]
    values = list(starts)
    if not values:
        return ["No paper starts were given; the first paper starts on page 1."]
    # bool is an int in Python; "True" as a page number is a mistake, not page 1.
    if not all(isinstance(value, int) and not isinstance(value, bool) for value in values):
        return ["Every paper start must be a whole page number."]
    errors: list[str] = []
    if values[0] != 1:
        errors.append(f"The first paper must start on page 1, not page {values[0]}.")
    outside = [value for value in values if not 1 <= value <= count]
    if outside:
        listed = ", ".join(str(value) for value in outside)
        errors.append(f"Page(s) {listed} are not in the scan, which has {count} page(s).")
    repeats = [later for earlier, later in zip(values, values[1:]) if later <= earlier]
    if repeats:
        listed = ", ".join(str(value) for value in repeats)
        errors.append(
            f"Paper starts must go up page by page with no repeats; check page(s) {listed}."
        )
    return errors


def scan_digest(pdf: str | Path) -> str:
    """The scan's content hash: the one the extraction manifest and the run
    ledger already use, so all three agree on what "the same scan" means."""
    from opengrader.core.submissions.manifest import file_fingerprint

    return file_fingerprint(pdf)


def plan_digest(plan: SplitPlan) -> str:
    """What decides the cut: the scan and the starts. The note, author and
    time do not, so rewording a note never cuts the scan again."""
    from opengrader.core.submissions.manifest import settings_fingerprint

    return settings_fingerprint({"scan_sha256": plan.scan_sha256, "starts": list(plan.starts)})


def paper_ranges(plan: SplitPlan) -> list[tuple[int, int]]:
    """Each paper's (first page, last page), 1-based and inclusive."""
    ends = [start - 1 for start in plan.starts[1:]] + [plan.page_count]
    return list(zip(plan.starts, ends))


def describe_plan(plan: SplitPlan) -> list[str]:
    """One line per paper: "Paper 1: scan pages 1–6"."""
    lines = []
    for number, (first, last) in enumerate(paper_ranges(plan), start=1):
        pages = f"scan page {first}" if first == last else f"scan pages {first}–{last}"
        lines.append(f"Paper {number}: {pages}")
    return lines


def plan_errors(plan: SplitPlan) -> list[str]:
    errors = validate_starts(plan.starts, plan.page_count)
    if not plan.scan_sha256:
        errors.append("The plan does not say which scan it was made for.")
    return errors


def load_plan_file(path: str | Path) -> SplitPlan:
    """Read a split-plan JSON file. Raises ValueError, in plain words, when
    it is missing, malformed or invalid (a caller that must not be blocked
    by a broken file uses `read_split_plan` instead)."""
    try:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
    except OSError as exc:
        raise ValueError(f"Can't read the split plan {path}: {exc.strerror or exc}") from None
    except ValueError:
        raise ValueError(f"The split plan {path} is not valid JSON.") from None
    if not isinstance(raw, dict):
        raise ValueError(f"The split plan {path} is not a split plan.")
    if raw.get("format", SPLIT_PLAN_FORMAT) != SPLIT_PLAN_FORMAT:
        raise ValueError(
            f"The split plan {path} was written by a newer Opengrader; update Opengrader to use it."
        )
    starts = raw.get("starts")
    page_count = raw.get("page_count")
    if not isinstance(starts, list) or not isinstance(page_count, int) or isinstance(page_count, bool):
        raise ValueError(f"The split plan {path} has no page starts or page count.")
    plan = SplitPlan(
        scan_name=str(raw.get("scan_name", "")),
        scan_sha256=str(raw.get("scan_sha256", "")),
        page_count=page_count,
        starts=tuple(starts),
        by=str(raw.get("by", "assistant")),
        note=str(raw.get("note", "")),
        created_at=str(raw.get("created_at", "")),
    )
    errors = plan_errors(plan)
    if errors:
        raise ValueError(f"The split plan {path} can't be used: " + " ".join(errors))
    return plan


def write_split_plan(class_folder: str | Path, plan: SplitPlan, section: str = "") -> Path:
    """Accept `plan`: write it where the split stage looks. Refuses
    (ValueError) a plan that could not be applied."""
    errors = plan_errors(plan)
    if errors:
        raise ValueError(" ".join(errors))
    if not plan.created_at:
        from opengrader.core.submissions.manifest import utc_timestamp

        plan = replace(plan, created_at=utc_timestamp())
    path = plan_path(class_folder, section)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "format": SPLIT_PLAN_FORMAT,
        "scan_name": plan.scan_name,
        "scan_sha256": plan.scan_sha256,
        "page_count": plan.page_count,
        "starts": list(plan.starts),
        "by": plan.by,
        "note": plan.note,
        "created_at": plan.created_at,
    }
    # Written aside and moved into place, so a run starting at the same moment
    # reads the old plan or the new one, never half a file.
    temporary = path.with_name(f".{path.name}.tmp")
    temporary.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    os.replace(temporary, path)
    return path


def read_split_plan(class_folder: str | Path, section: str = "") -> SplitPlan | None:
    """The accepted plan, or None when there is none or it can't be used."""
    path = plan_path(class_folder, section)
    if not path.is_file():
        return None
    try:
        return load_plan_file(path)
    except ValueError:
        return None


def plan_for(
    class_folder: str | Path, scan_pdf: str | Path, section: str = ""
) -> tuple[SplitPlan | None, str]:
    """The accepted plan if it was made for exactly this scan file.

    Otherwise (None, reason): reason is "" when there simply is no plan, and
    says why in plain words when there is one that was not used.
    """
    path = plan_path(class_folder, section)
    if not path.is_file():
        return None, ""
    plan = read_split_plan(class_folder, section)
    if plan is None:
        return None, (
            f"The split plan {path.name} could not be read, so it was not used; "
            "mark where the papers start again."
        )
    if scan_digest(scan_pdf) != plan.scan_sha256:
        name = plan.scan_name or "another scan"
        return None, (
            f"The accepted split plan was made for {name}, and {Path(scan_pdf).name} "
            "is not that file any more (it was replaced or scanned again), so the "
            "plan was not used. Mark where the papers start again."
        )
    return plan, ""


def clear_split_plan(class_folder: str | Path, section: str = "") -> None:
    plan_path(class_folder, section).unlink(missing_ok=True)
