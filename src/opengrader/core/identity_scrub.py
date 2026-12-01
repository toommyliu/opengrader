"""Taking a student's name and ID out of text before a model reads it.

Two places need this and they must agree:

* the teacher's assistant packet (`core/agent/packet.py`), where a student's
  own transcribed text is scrubbed before the packet leaves the class folder;
* every prompt that carries a student's written answer to a text model
  (automated grading, AI draft grades, AI rubric drafts, llm-eval).

A written answer sometimes holds the student's name ("Thanks, Priya") or ID,
or a classmate's (group work, "ask Sam Lee"). A grade must never depend on
who wrote the answer, and a name sent to a cloud model cannot be taken back,
so the text is scrubbed on every provider, local ones too: it is cheap.

What is scrubbed:

* the student's OWN full name, "Last, First", each name part of three or more
  letters (case-sensitive, so "Will" the name is hit and "will" the word is
  not) and their ID;
* every ROSTER student's ID, and full name (all parts together, in either
  order, any case). A classmate's single name part is left alone: a roster
  holds hundreds of first names and many are ordinary words ("Rose", "Mark").

No heavy imports here: the grading and agent code both import this module.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Sequence
from functools import lru_cache

Identity = tuple[str, str]  # (full name, student id)

_NAME_REMOVED = "[name removed]"
_ID_REMOVED = "[id removed]"
_MIN_NAME_PART = 3
_MIN_ID_DIGITS = 4

Pattern = tuple[re.Pattern[str], str]


def identity_patterns(name: str, student_id: str) -> list[Pattern]:
    """The patterns that remove ONE student's own name and ID from text."""
    patterns: list[Pattern] = []
    name = " ".join(name.split())
    if name:
        parts = name.split(" ")
        whole = [name]
        if len(parts) > 1:
            whole.append(f"{parts[-1]}, {' '.join(parts[:-1])}")
        for text in whole:
            patterns.append(
                (re.compile(rf"(?<!\w){re.escape(text)}(?!\w)", re.IGNORECASE), _NAME_REMOVED)
            )
        for part in parts:
            if len(part) >= _MIN_NAME_PART:
                # Case-sensitive: "Will" the name, not "will" the word.
                patterns.append(
                    (re.compile(rf"(?<!\w){re.escape(part)}(?!\w)"), _NAME_REMOVED)
                )
    student_id = student_id.strip()
    if len(student_id) >= _MIN_ID_DIGITS:
        patterns.append(
            (re.compile(rf"(?<![0-9A-Za-z]){re.escape(student_id)}(?![0-9A-Za-z])", re.IGNORECASE), _ID_REMOVED)
        )
    return patterns


def scrub_text(text: str, patterns: Sequence[Pattern]) -> str:
    for pattern, replacement in patterns:
        text = pattern.sub(replacement, text)
    return text


def _first_last(name: str) -> str:
    """"Doe, Jane" (roster style) as "Jane Doe"; any other name, tidied."""
    name = " ".join(name.split())
    if "," in name:
        last, _, first = name.partition(",")
        name = f"{first.strip()} {last.strip()}".strip()
    return name


@lru_cache(maxsize=4096)
def _own_patterns(name: str, student_id: str) -> tuple[Pattern, ...]:
    return tuple(identity_patterns(_first_last(name), student_id))


def _name_variants(name: str) -> list[str]:
    """The full-name spellings to remove for a roster student: "First Last"
    and "Last, First". A one-word name has no full form worth matching."""
    tidy = _first_last(name)
    parts = tidy.split(" ")
    if len(parts) < 2:
        return []
    return [tidy, f"{parts[-1]}, {' '.join(parts[:-1])}"]


def _alternation(texts: Iterable[str], *, flexible_space: bool) -> str:
    # Longest first so "Mary Ann Lee" is tried before "Ann Lee".
    unique = sorted(set(texts), key=len, reverse=True)
    escaped = [re.escape(text) for text in unique]
    if flexible_space:
        escaped = [e.replace("\\ ", r"\s+").replace(",", r"\s*,") for e in escaped]
        # re.escape leaves "," alone, so the comma replace above is safe.
    return "|".join(escaped)


class IdentityScrubber:
    """Scrubs a roster's IDs and full names, plus one student's own identity.

    Built once per roster (the regexes are compiled here, not per answer;
    grading calls it for every answer). `for_student` returns the plain
    `str -> str` callable the grading prompts take.
    """

    def __init__(self, roster: Iterable[Identity] = ()) -> None:
        names: list[str] = []
        ids: list[str] = []
        for name, student_id in roster:
            names.extend(_name_variants(name))
            student_id = student_id.strip()
            if len(student_id) >= _MIN_ID_DIGITS:
                ids.append(student_id)
        self._name_re = (
            re.compile(rf"(?<!\w)(?:{_alternation(names, flexible_space=True)})(?!\w)", re.IGNORECASE)
            if names
            else None
        )
        self._id_re = (
            re.compile(
                rf"(?<![0-9A-Za-z])(?:{_alternation(ids, flexible_space=False)})(?![0-9A-Za-z])",
                re.IGNORECASE,
            )
            if ids
            else None
        )

    def scrub(self, text: str, own: Iterable[Identity] = ()) -> str:
        if not text:
            return text
        # Own identity first: it also catches the student's single name parts.
        for name, student_id in own:
            text = scrub_text(text, _own_patterns(name, student_id))
        if self._name_re is not None:
            text = self._name_re.sub(_NAME_REMOVED, text)
        if self._id_re is not None:
            text = self._id_re.sub(_ID_REMOVED, text)
        return text

    def for_students(self, own: Iterable[Identity] = ()) -> Callable[[str], str]:
        """A `text -> text` scrub for answers written by these students."""
        own = tuple(own)
        return lambda text: self.scrub(text, own)


NO_ROSTER = IdentityScrubber()


def roster_identities(*folders: "str | object") -> list[Identity]:
    """The roster students of these class folders, or [] when none is found.

    The reading lives in `core.agent.page_redaction.class_identities`; it is
    imported here, not at module scope, because that module pulls in the
    page-painting code this module must not depend on.
    """
    try:
        from opengrader.core.agent.page_redaction import class_identities

        return class_identities(*folders)  # type: ignore[arg-type]
    except Exception:  # noqa: BLE001 - own name/ID are still scrubbed
        return []
