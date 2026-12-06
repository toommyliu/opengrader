from pathlib import Path


from opengrader.core.submissions.regrade import open_regrade_requests
from integration.tui.test_file_regrade import _provider


def test_file_regrade_persists_a_request(tmp_path: Path) -> None:
    provider = _provider(tmp_path)
    provider.file_regrade(student_id="111", reason="Method is valid", question_id="q1")

    requests = open_regrade_requests(provider.submissions_path)
    assert len(requests) == 1
    assert requests[0].student_id == "111"
    assert requests[0].question_id == "q1"
    assert requests[0].reason == "Method is valid"
    assert requests[0].source == "instructor"


def test_file_regrade_whole_assignment(tmp_path: Path) -> None:
    provider = _provider(tmp_path)
    provider.file_regrade(student_id="222", reason="Totals are off")
    requests = open_regrade_requests(provider.submissions_path)
    assert requests[0].question_id == ""


def test_regrade_student_choices_are_id_label_pairs_sorted_by_name(tmp_path: Path) -> None:
    provider = _provider(tmp_path)
    choices = provider.regrade_student_choices()
    assert choices == [
        ("222", "Andy Cortes · 222"),
        ("111", "Tommy Liu · 111"),
    ]


def test_regrade_question_choices_humanize_ids(tmp_path: Path) -> None:
    provider = _provider(tmp_path)
    assert provider.regrade_question_choices() == [("q1", "Question 1")]


def test_student_identity_for_item(tmp_path: Path) -> None:
    provider = _provider(tmp_path)
    assert provider.student_identity_for_item("s1") == ("111", "Tommy Liu")
    assert provider.student_identity_for_item("s2") == ("222", "Andy Cortes")
    assert provider.student_identity_for_item("s99") is None
    assert provider.student_identity_for_item(None) is None
