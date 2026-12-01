"""The workspace's AI drafts keep students' names and IDs out of what a model sees.

The routes themselves need a running service and a model; these check the two
helpers every route goes through: `_roster` (the text scrub) and
`_class_reader` (the class a cloud reader paints out of answer crops).
"""

from __future__ import annotations

from types import SimpleNamespace

from opengrader.core.ocr.vision_reader import GuardedVisionReader
from opengrader.server.workspace import ai_drafts


class _Workspace:
    def submissions(self, assignment_id):
        assert assignment_id == "a1"
        return [
            SimpleNamespace(id=1, student_name="Priya Shah", student_id="302918475"),
            SimpleNamespace(id=2, student_name="Sam Lee", student_id="301112222"),
        ]


def test_the_roster_scrubs_own_and_classmates_from_answer_text() -> None:
    scrubber, own = ai_drafts._roster(_Workspace(), "a1")
    scrub = scrubber.for_students([own["1"]])
    text = scrub("Priya worked with Sam Lee (301112222); my id is 302918475.")
    assert "Priya" not in text
    assert "Sam Lee" not in text
    assert "301112222" not in text and "302918475" not in text


def test_a_cloud_reader_is_told_the_class() -> None:
    reader = GuardedVisionReader(inner=object(), provider="p", host="https://example.invalid", cloud=True)
    told = ai_drafts._class_reader(reader, _Workspace(), "a1")
    assert set(told.classmates) == {("Priya Shah", "302918475"), ("Sam Lee", "301112222")}


def test_a_reader_that_is_not_a_guard_is_left_alone() -> None:
    stub = object()
    assert ai_drafts._class_reader(stub, _Workspace(), "a1") is stub
