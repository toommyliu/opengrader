from __future__ import annotations

from pathlib import Path

import pytest

from opengrader.cli.answer_key import run_cli
from opengrader.core.qa_file import parse_qa_markdown
from unit.cli.test_answer_key import FRIENDLY_LINES, _as_scan, _assert_valid_solutions_markdown, _pdf, answer_key_pdf


def test_pdf_blank_template_extraction_produces_valid_qa(answer_key_pdf: Path, tmp_path: Path) -> None:
    output_path = tmp_path / "solutions.md"
    run_cli(
        [
            "--input", str(answer_key_pdf),
            "--output", str(output_path),
            "--blank-template", str(answer_key_pdf),
        ]
    )
    _assert_valid_solutions_markdown(output_path)


def test_a_scan_numbered_with_brackets_and_no_points_is_found(tmp_path: Path) -> None:
    typed = _pdf(
        tmp_path / "typed.pdf",
        [
            "1) What is 2 + 2?",
            "Solution: 4",
            "",
            "2) What color is the sky? (4 points)",
            "Solution: blue",
        ],
    )
    src = _as_scan(typed, tmp_path / "scan.pdf")
    out = tmp_path / "qa.md"
    said: list[str] = []

    run_cli(
        ["--input", str(src), "--output", str(out), "--no-llm-read-scans"],
        status_callback=said.append,
    )

    first, second = parse_qa_markdown(out.read_text()).questions
    assert first.points == 10 and "2 + 2" in first.prompt and "4" in first.answers
    # Points at the end of the line are read, and taken out of the question.
    assert second.points == 4 and "blue" in second.answers
    assert "points" not in second.prompt.lower()
    assert any("1 of 2 questions" in line for line in said)


def test_a_scan_with_nothing_numbered_says_how_to_number_it(tmp_path: Path, capsys) -> None:
    typed = _pdf(tmp_path / "typed.pdf", ["Just some prose.", "And a little more of it."])
    src = _as_scan(typed, tmp_path / "scan.pdf")

    with pytest.raises(SystemExit):
        run_cli(["--input", str(src), "--output", str(tmp_path / "qa.md"), "--no-llm-read-scans"])

    assert "'1.' or '1)'" in capsys.readouterr().err


def test_a_scan_is_read_by_the_same_rules_as_a_typed_file(tmp_path: Path) -> None:
    typed = _pdf(tmp_path / "typed.pdf", FRIENDLY_LINES)
    from_text, from_scan = tmp_path / "text.md", tmp_path / "scan.md"

    run_cli(["--input", str(typed), "--output", str(from_text)])
    run_cli(
        [
            "--input", str(_as_scan(typed, tmp_path / "scan.pdf")),
            "--output", str(from_scan),
            "--no-llm-read-scans",
        ]
    )

    # Answer: lines, several answers, parts and points at the end of the line
    # all come out of the scan as they do out of the typed PDF.
    assert parse_qa_markdown(from_scan.read_text()).questions == parse_qa_markdown(
        from_text.read_text()
    ).questions
