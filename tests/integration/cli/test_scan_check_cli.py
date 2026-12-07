from opengrader.cli import run_command
from opengrader.cli import scan_check as cli
from unit.cli.test_scan_check_cli import _pdf, upright, upside_down


def test_fix_across_a_directory_writes_into_the_output_directory(
    tmp_path, upside_down
) -> None:
    scans = tmp_path / "split"
    scans.mkdir()
    _pdf(scans / "submission-0001.pdf")
    _pdf(scans / "submission-0002.pdf")
    out = tmp_path / "upright"

    run_command(cli.command, ["--input", str(scans), "--fix", "--output", str(out)])

    assert sorted(path.name for path in out.glob("*.pdf")) == [
        "submission-0001.pdf",
        "submission-0002.pdf",
    ]


def test_page_count_mismatch_is_reported_for_a_bundle(
    tmp_path, upright, capsys
) -> None:
    run_command(
        cli.command,
        [
            "--input", str(_pdf(tmp_path / "scan.pdf", pages=5)),
            "--pages-per-submission", "2",
        ]
    )
    assert "not a whole number" in capsys.readouterr().out


def test_a_split_directory_is_measured_against_the_template(
    tmp_path, upright, capsys
) -> None:
    scans = tmp_path / "split"
    scans.mkdir()
    _pdf(scans / "submission-0001.pdf", pages=3)
    template = _pdf(tmp_path / "blank.pdf", pages=4)

    run_command(cli.command, ["--input", str(scans), "--blank-template", str(template)])

    out = capsys.readouterr().out
    assert "3 pages, but a submission should have 4" in out


def test_pages_per_submission_means_exact_length_for_a_directory(
    tmp_path, upright, capsys
) -> None:
    scans = tmp_path / "split"
    scans.mkdir()
    _pdf(scans / "submission-0001.pdf", pages=3)

    run_command(cli.command, ["--input", str(scans), "--pages-per-submission", "4"])

    assert "3 pages, but a submission should have 4" in capsys.readouterr().out
