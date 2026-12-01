"""See and move where each answer is cut from a student's pages."""

from __future__ import annotations

from pathlib import Path

import click

from opengrader.cli import CONTEXT_SETTINGS, Group
from opengrader.core.concurrency import ConcurrentModificationError
from opengrader.core.pages.regions import (
    RegionError,
    parse_pages,
    question_cuts,
    set_question_cut,
)

EPILOG = """\
\b
Examples:
  opengrader answer-cuts show submissions/smithjohn_1001_501/
  opengrader answer-cuts set submissions/smithjohn_1001_501/ --question q3 --pages 2
  opengrader answer-cuts set submissions/smithjohn_1001_501/ --question q3 --pages 1:0.6-1,2:0-0.3

\b
When:
  A student who wrote their answers on their own paper is read by the
  numbers written beside the answers. A question whose number was not
  found shows the pages it must be on, and the paper is flagged. Look at
  the pages, then say where the answer is: a page (2), pages (2-3), or part
  of a page from a share of the way down to another (2:0.4-0.8).
  The browser app lets you draw the box instead.

\b
  The answer's crop is cut again and its old reading cleared; a grade
  already given is kept.
"""


def _submission_file(path: str) -> Path:
    target = Path(path)
    if target.is_dir():
        found = sorted(target.glob("*.submission.md"))
        if len(found) != 1:
            raise click.UsageError(f"{target} holds {len(found)} .submission.md files; name one")
        return found[0]
    if not target.name.endswith(".submission.md"):
        raise click.UsageError(f"{target} is not a .submission.md file or its folder")
    return target


def _describe(segments) -> str:  # noqa: ANN001
    parts = []
    for segment in segments:
        _x0, y0, _x1, y1 = segment.box
        if y0 <= 0.02 and y1 >= 0.98:
            parts.append(f"page {segment.page}")
        else:
            parts.append(f"page {segment.page} {y0:.0%}–{y1:.0%} down")
    return ", ".join(parts) or "nowhere (no crop)"


@click.group("answer-cuts", cls=Group, context_settings=CONTEXT_SETTINGS, epilog=EPILOG)
def command() -> None:
    """See and move where each answer is cut from a student's pages."""


@command.command("show", context_settings=CONTEXT_SETTINGS)
@click.argument("submission")
def show(submission: str) -> None:
    """List each question's crop and how it was placed."""
    path = _submission_file(submission)
    for cut in question_cuts(path):
        how = {
            "numbers": "by the number written beside it",
            "guess": "NOT FOUND: the pages it must be on; check it",
            "person": "placed by hand",
            "assistant": "placed by your AI assistant, then accepted by you",
        }.get(cut.by, "")
        print(f"  {cut.question_id:<6} {_describe(cut.segments)}" + (f"  ({how})" if how else ""))


@command.command("set", context_settings=CONTEXT_SETTINGS)
@click.argument("submission")
@click.option("--question", "question_id", required=True, help="The question, as the file names it (q3, q3a).")
@click.option("--pages", "pages", required=True, help="2, 2-3, or 2:0.4-0.8; several with commas.")
def set_cut(submission: str, question_id: str, pages: str) -> None:
    """Cut one question's answer from the pages you name."""
    path = _submission_file(submission)
    try:
        set_question_cut(path, question_id, parse_pages(pages))
    except RegionError as exc:
        raise click.ClickException(str(exc)) from None
    except ConcurrentModificationError as exc:
        raise click.ClickException(f"{exc} — run it again to use the newer file") from None
    cut = next(cut for cut in question_cuts(path) if cut.question_id == question_id)
    print(f"  {question_id} now comes from {_describe(cut.segments)}; its reading was cleared.")
