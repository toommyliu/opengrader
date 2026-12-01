"""What a class folder has, for deciding which assistant jobs make sense now.

The classic Tools page asks for one class folder and shows only the jobs
that fit it: writing the answer key while there is none (or it has blank
answers), drafting a standard key when a blank assignment is there to read
it from, grading and drafting rubrics once there are submissions.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from opengrader.core.class_folder import scan_class_folder
from opengrader.core.export.gradebook import discover_submission_paths

from .common import AgentError

__all__ = ["ClassState", "read_class_state"]


@dataclass(frozen=True)
class ClassState:
    folder: Path
    qa_file: Path | None = None
    key_problem: str = ""  # the answer key is there but does not load
    unanswered: int = 0
    rubric_gaps: int = 0
    blank_template: Path | None = None
    submissions: Path | None = None
    submission_count: int = 0
    # Set when the folder is (inside) a workspace: nothing is offered there.
    workspace: Path | None = None
    # A blank assignment Opengrader did not print and no region map reads it
    # by: the assistant can draw the answer areas (`layout_regions`).
    regions_job: bool = False
    # Papers with an answer whose place was a guess (`layout_cuts`).
    guessed_papers: int = 0
    # Assistant folders holding page pictures (split / cuts; a regions folder
    # holds only the blank assignment) that were never used and are over a week old.
    stale_folders: int = 0

    @property
    def can_find_regions(self) -> bool:
        return self.workspace is None and self.regions_job

    @property
    def can_place_cuts(self) -> bool:
        return self.workspace is None and self.guessed_papers > 0

    @property
    def needs_key(self) -> bool:
        if self.workspace is not None:
            return False
        return self.qa_file is None or bool(self.key_problem) or self.unanswered > 0

    @property
    def can_draft_standard_key(self) -> bool:
        return self.workspace is None and self.qa_file is None and self.blank_template is not None

    @property
    def can_grade(self) -> bool:
        return (
            self.workspace is None
            and self.submission_count > 0
            and self.qa_file is not None
            and not self.key_problem
        )

    @property
    def can_draft_rubrics(self) -> bool:
        return self.can_grade and self.rubric_gaps > 0

    def describe(self) -> str:
        if self.workspace is not None:
            return (
                f"a workspace ({self.workspace.name}), whose grades live in its database. "
                "Open it (opengrader tui) and press A on its assignment list for the AI assistant"
            )
        parts: list[str] = []
        if self.qa_file is None:
            parts.append("no answer key yet")
        elif self.key_problem:
            parts.append(f"{self.qa_file.name} does not load: {self.key_problem}")
        else:
            key = f"answer key {self.qa_file.name}"
            if self.unanswered:
                key += f" ({self.unanswered} question(s) without an answer)"
            parts.append(key)
        if self.blank_template is not None and self.qa_file is None:
            parts.append(f"blank assignment {self.blank_template.name}")
        parts.append(f"{self.submission_count} submission(s)" if self.submission_count else "no submissions yet")
        return " · ".join(parts)


def read_class_state(folder: str | Path) -> ClassState:
    from opengrader.core.qa_file.answers import unanswered_count
    from opengrader.core.qa_file.markdown import parse_qa_markdown

    from .packet import rubric_gaps

    from .common import workspace_root

    root = workspace_root(folder)
    if root is not None:
        return ClassState(folder=Path(folder).expanduser().resolve(), workspace=root)
    found = scan_class_folder(folder)
    unanswered = gaps = 0
    problem = ""
    if found.qa_file is not None:
        text = found.qa_file.read_text(encoding="utf-8")
        try:
            document = parse_qa_markdown(text)
        except ValueError as exc:
            problem = str(exc)
        else:
            unanswered = unanswered_count(text)
            gaps = len(rubric_gaps(document))
    count = len(discover_submission_paths(found.submissions)) if found.submissions else 0
    return ClassState(
        folder=found.folder,
        qa_file=found.qa_file,
        key_problem=problem,
        unanswered=unanswered,
        rubric_gaps=gaps,
        blank_template=found.blank_template,
        submissions=found.submissions,
        submission_count=count,
        regions_job=_needs_region_map(found.folder),
        guessed_papers=_guessed_paper_count(found.folder, count),
        stale_folders=len(stale_picture_folders(found.folder)),
    )


def stale_picture_folders(folder: Path) -> list:
    """Unused split/cuts folders older than a week (reads only the small
    record files, so it is cheap enough for the card's refresh)."""
    from .layout import stale_layout_folders

    try:
        return stale_layout_folders(folder, purposes=("split", "cuts"))
    except (AgentError, OSError, ValueError):
        return []


def _needs_region_map(folder: Path) -> bool:
    """A blank template that is not Opengrader's own and has no region map yet.

    Reads the template's text with fitz (no OCR), so it is cheap.
    """
    from opengrader.core.region_map import default_region_map_path

    from .layout_regions import find_template, is_opengrader_template

    try:
        template = find_template(folder)
        if default_region_map_path(template).exists():
            return False
        return not is_opengrader_template(template)
    except (AgentError, OSError, ValueError, RuntimeError):
        return False


def _guessed_paper_count(folder: Path, submissions: int) -> int:
    """How many papers have an answer whose place was guessed (reads small
    `regions.json` files only; nothing when there are no submissions)."""
    if not submissions:
        return 0
    from .layout_cuts import guessed_papers

    try:
        return len(guessed_papers(folder))
    except (AgentError, OSError, ValueError):
        return 0
