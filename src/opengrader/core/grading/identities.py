"""Who the students of a graded folder are, for scrubbing model prompts.

`core/identity_scrub.py` does the scrubbing; this finds the people. The
roster comes from two places, both read-only:

* the class folder's roster file(s), found next to the submissions or one
  folder above them (submissions usually sit in a subfolder of the class);
* the `.submission.md` files themselves, each of which names its student.

Anything that cannot be read is skipped: own name and ID are still scrubbed
by the caller, and a missing roster only means classmates' names are not.
"""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

from opengrader.core.identity_scrub import (
    NO_ROSTER,
    Identity,
    IdentityScrubber,
    roster_identities,
)


def submission_identities(paths: Iterable[Path]) -> list[Identity]:
    from opengrader.core.submissions.student_file import load_student_submission_markdown

    found: dict[Identity, None] = {}
    for path in paths:
        try:
            document = load_student_submission_markdown(path)
        except (OSError, ValueError):
            continue
        identity = (" ".join(document.student_name.split()), document.student_id.strip())
        if any(identity):
            found[identity] = None
    return list(found)


def folder_scrubber(
    folder: Path | None = None, *, submissions: Iterable[Path] = ()
) -> IdentityScrubber:
    """A scrubber for the roster of `folder` (and its parent) plus the
    students named by `submissions`. Empty input gives `NO_ROSTER`."""
    identities: dict[Identity, None] = {}
    if folder is not None:
        base = folder if folder.is_dir() else folder.parent
        identities.update(dict.fromkeys(roster_identities(base, base.parent)))
    identities.update(dict.fromkeys(submission_identities(submissions)))
    return IdentityScrubber(identities) if identities else NO_ROSTER
