"""Opening a class folder whose papers are not all matched to the roster."""


from opengrader.tui.ui.screens.review_queue_screen import (
    rank_roster,
)
from opengrader.core.roster import RosterStudent

from integration.tui.test_tui_app import workspace_provider  # noqa: F401 - fixture


def test_rank_roster_puts_the_closest_student_first_and_filters_by_typing() -> None:
    roster = [
        RosterStudent("111111111", "Tommy Liu"),
        RosterStudent("222222222", "Andy Cortes"),
        RosterStudent("333333333", "Amy Park"),
    ]
    ranked = rank_roster(roster, read_name="Andy Cortez", read_id="22228")
    assert ranked[0].student_id == "222222222"
    assert [s.name for s in rank_roster(roster, read_name="", read_id="", query="am")] == [
        "Amy Park"
    ]
    assert [s.name for s in rank_roster(roster, read_name="", read_id="", query="3333")] == [
        "Amy Park"
    ]
