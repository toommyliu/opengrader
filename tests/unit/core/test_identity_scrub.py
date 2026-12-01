from opengrader.core.identity_scrub import (
    NO_ROSTER,
    IdentityScrubber,
    identity_patterns,
    scrub_text,
)

ROSTER = [
    ("Priya Natarajan", "20481"),
    ("Lee, Samuel", "77310"),
    ("Rose Kim", "55123"),
    ("Mark", "99999"),  # a one-word name: only the ID is matched
]


def test_own_full_name_last_first_and_parts() -> None:
    patterns = identity_patterns("Ada Lovelace", "")
    assert scrub_text("Ada Lovelace here", patterns) == "[name removed] here"
    assert scrub_text("Lovelace, Ada here", patterns) == "[name removed] here"
    assert scrub_text("thanks Lovelace", patterns) == "thanks [name removed]"


def test_own_name_parts_are_case_sensitive_and_at_least_three_letters() -> None:
    patterns = identity_patterns("Will Li", "")
    assert scrub_text("Will said it will work, li", patterns) == "[name removed] said it will work, li"


def test_own_id_exact_but_not_inside_a_longer_number() -> None:
    patterns = identity_patterns("", "12345")
    assert scrub_text("id 12345.", patterns) == "id [id removed]."
    assert scrub_text("6123456 and 123456", patterns) == "6123456 and 123456"


def test_roster_ids_and_full_names_are_removed() -> None:
    s = IdentityScrubber(ROSTER)
    text = "Ask priya natarajan (20481) or Natarajan, Priya; Samuel Lee 77310; 99999."
    out = s.scrub(text)
    assert "20481" not in out and "77310" not in out and "99999" not in out
    assert "atarajan" not in out
    assert "Samuel Lee" not in out
    assert out.count("[name removed]") == 3


def test_a_classmates_single_name_part_stays() -> None:
    s = IdentityScrubber(ROSTER)
    text = "A rose is a rose; mark the answer; Priya agrees."
    assert s.scrub(text) == text


def test_id_inside_a_longer_number_stays() -> None:
    s = IdentityScrubber(ROSTER)
    assert s.scrub("1204819 and 204810") == "1204819 and 204810"


def test_short_roster_ids_are_ignored() -> None:
    s = IdentityScrubber([("Zed Zee", "123")])
    assert s.scrub("room 123") == "room 123"


def test_own_identity_adds_single_parts_on_top_of_the_roster() -> None:
    s = IdentityScrubber(ROSTER)
    own = [("Lee, Samuel", "77310")]
    # Roster-style own name is read as "Samuel Lee"; the part "Samuel" goes too.
    assert s.scrub("Samuel wrote 77310", own) == "[name removed] wrote [id removed]"
    # Without being the author, the same part stays.
    assert s.scrub("Samuel wrote") == "Samuel wrote"


def test_empty_roster_and_empty_identity_are_no_ops() -> None:
    assert NO_ROSTER.scrub("Priya 20481") == "Priya 20481"
    assert NO_ROSTER.scrub("Priya 20481", [("", "")]) == "Priya 20481"
    assert IdentityScrubber([("", ""), ("  ", "  ")]).scrub("x") == "x"
    assert NO_ROSTER.for_students([])("") == ""


def test_for_students_returns_a_plain_callable() -> None:
    scrub = IdentityScrubber(ROSTER).for_students([("Ada Lovelace", "4242")])
    assert scrub("Ada and Rose Kim 4242") == "[name removed] and [name removed] [id removed]"
