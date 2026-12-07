from __future__ import annotations

import os
from pathlib import Path

import pytest

from opengrader.core import homebrew
from opengrader.core.homebrew import HomebrewError, brew_install
from unit.core.test_homebrew import _fake_brew, needs_shell


@needs_shell
def test_install_runs_brew_install_with_the_formulae_and_reports_its_output(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    record = tmp_path / "argv"
    brew = _fake_brew(
        tmp_path / "bin",
        f'printf \'%s\\n\' "$*" > "{record}"\necho "==> Pouring node"\necho\necho done',
    )
    monkeypatch.setenv("PATH", "/usr/bin:/bin")
    lines: list[str] = []
    started: list[object] = []

    brew_install(
        brew, ["node"], on_line=lines.append, on_start=started.append
    )

    assert record.read_text().strip() == "install node"
    assert lines == ["==> Pouring node", "done"]
    assert len(started) == 1


@needs_shell
def test_a_homebrew_found_off_path_is_put_on_path_after_installing(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    brew = _fake_brew(tmp_path / "bin", "exit 0")
    monkeypatch.setenv("PATH", "/usr/bin:/bin")

    brew_install(brew, ["tesseract"])

    assert os.environ["PATH"].split(os.pathsep) == [
        "/usr/bin",
        "/bin",
        str(tmp_path / "bin"),
    ]


@needs_shell
def test_a_failed_install_raises_with_the_last_output_and_leaves_path_alone(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    brew = _fake_brew(tmp_path / "bin", 'echo "Error: no bottle available"\nexit 1')
    monkeypatch.setenv("PATH", "/usr/bin:/bin")

    with pytest.raises(HomebrewError) as caught:
        brew_install(brew, ["tesseract"])

    assert "exit 1" in str(caught.value)
    assert caught.value.tail == "Error: no bottle available"
    assert os.environ["PATH"] == "/usr/bin:/bin"


def test_a_brew_that_cannot_start_is_reported_not_raised_raw(tmp_path: Path) -> None:
    with pytest.raises(HomebrewError, match="could not start"):
        brew_install(str(tmp_path / "missing" / "brew"), ["tesseract"])


# --- Set up Homebrew: the Terminal hand-off ---------------------------------


@needs_shell
def test_the_version_is_the_first_line_of_brew_version(tmp_path: Path) -> None:
    brew = _fake_brew(tmp_path / "bin", 'echo "Homebrew 4.4.1"\necho "more"')

    assert homebrew.homebrew_version(brew) == "Homebrew 4.4.1"


@needs_shell
def test_a_brew_that_fails_has_no_version(tmp_path: Path) -> None:
    brew = _fake_brew(tmp_path / "bin", "exit 3")

    assert homebrew.homebrew_version(brew) is None
    assert homebrew.homebrew_version(str(tmp_path / "nowhere" / "brew")) is None
