from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

from opengrader.core import homebrew
from opengrader.core.homebrew import HomebrewError, brew_install, find_homebrew

needs_shell = pytest.mark.skipif(
    sys.platform == "win32", reason="the stand-in brew is a shell script"
)


def _fake_brew(directory: Path, body: str) -> str:
    directory.mkdir(parents=True, exist_ok=True)
    brew = directory / "brew"
    brew.write_text(f"#!/bin/bash\n{body}\n")
    brew.chmod(0o755)
    return str(brew)


def test_homebrew_is_only_looked_for_on_a_mac(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(homebrew.sys, "platform", "linux")
    monkeypatch.setattr(
        homebrew.shutil, "which", lambda *args, **kwargs: "/usr/bin/brew"
    )

    assert find_homebrew() is None


def test_homebrew_on_path_is_found(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(homebrew.sys, "platform", "darwin")
    monkeypatch.setattr(
        homebrew.shutil,
        "which",
        lambda name, path=None: "/somewhere/brew" if path is None else None,
    )

    assert find_homebrew() == "/somewhere/brew"


@needs_shell
def test_homebrew_off_path_is_found_where_it_usually_lives(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    brew = _fake_brew(tmp_path / "homebrew" / "bin", "exit 0")
    monkeypatch.setattr(homebrew.sys, "platform", "darwin")
    monkeypatch.setattr(
        homebrew, "_HOMEBREW_DIRS", (str(tmp_path / "homebrew" / "bin"),)
    )
    monkeypatch.setenv("PATH", "/usr/bin:/bin")

    assert find_homebrew() == brew


def test_no_homebrew_anywhere_is_none(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(homebrew.sys, "platform", "darwin")
    monkeypatch.setattr(homebrew, "_HOMEBREW_DIRS", (str(tmp_path),))
    monkeypatch.setenv("PATH", str(tmp_path))

    assert find_homebrew() is None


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


def test_the_installer_script_runs_the_official_command_and_says_what_next() -> None:
    script = homebrew.installer_script()

    assert script.startswith("#!/bin/bash\n")
    assert homebrew.HOMEBREW_INSTALL_COMMAND in script.splitlines()
    assert "raw.githubusercontent.com/Homebrew/install/HEAD/install.sh" in script
    assert "press Run checks" in script
    assert 'rm -f "$0"' in script


def _completed(returncode: int, stderr: str = "") -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess(args=[], returncode=returncode, stdout="", stderr=stderr)


def test_terminal_is_opened_on_the_installer_script(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(homebrew.sys, "platform", "darwin")
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    calls: list[list[str]] = []

    def fake_run(argv, **kwargs):  # noqa: ANN001, ANN003
        calls.append(list(argv))
        return _completed(0)

    script = homebrew.open_installer_in_terminal(run=fake_run)

    assert calls == [["open", "-a", "Terminal", str(script)]]
    assert script.parent == tmp_path
    assert script.suffix == ".command"
    assert script.read_text(encoding="utf-8") == homebrew.installer_script()
    assert os.access(script, os.X_OK)


def test_terminal_that_will_not_open_raises_and_leaves_no_script(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(homebrew.sys, "platform", "darwin")
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))

    with pytest.raises(HomebrewError, match="Unable to find application"):
        homebrew.open_installer_in_terminal(
            run=lambda argv, **kwargs: _completed(1, "Unable to find application named 'Terminal'")
        )
    assert list(tmp_path.iterdir()) == []


def test_homebrew_is_only_set_up_from_a_mac(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(homebrew.sys, "platform", "linux")

    def never(*args, **kwargs):  # noqa: ANN002, ANN003
        raise AssertionError("nothing may be opened off a Mac")

    with pytest.raises(HomebrewError, match="only on a Mac"):
        homebrew.open_installer_in_terminal(run=never)
