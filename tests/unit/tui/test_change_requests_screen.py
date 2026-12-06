"""Shift+Q: an instructor approves or dismisses graders' change requests."""

from __future__ import annotations


from opengrader.core.workspace.models import ChangeRequest
from opengrader.tui.ui.screens.change_requests_screen import describe_request


def _request(number: int) -> ChangeRequest:
    return ChangeRequest(
        id=number, assignment_id="a", submission_id=12, question_id="q3",
        requested_by="bob", graded_by="alice", created="now", status="pending",
        rubric_labels=["Partially Correct"], points_awarded=None, score_mode="rubric",
        analysis="Shows the work.", current_rubric_labels=["Incorrect"], current_points=0,
    )


def test_a_request_reads_as_who_asks_for_what_against_what_stands() -> None:
    assert describe_request(_request(1)) == (
        'Submission 12 · q3: bob asks for Partially Correct — "Shows the work.". '
        "Now: Incorrect (0 pts), given by alice."
    )
