"""Installing what Opengrader needs from inside the app (macOS, through Homebrew).

`core.environment` only looks; this is the one place that installs a
program, and only when asked to: the Doctor screen's Install Tesseract
button and the browser app's Install Node.js (`core/browser_app`).

Homebrew itself is never installed *by* Opengrader: its installer asks for an
administrator password and questions only a person can answer. What the
Doctor's *Set up Homebrew…* offers instead (`open_installer_in_terminal`) is
to open Terminal running Homebrew's official installer, where the user sees
everything and types the password themselves; Opengrader neither watches nor
waits for it, and the next *Run checks* is what finds Homebrew. (Ollama is not
installed from here either: a local AI is the teacher's to set up —
`opengrader ai-readme --local`.)
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from collections import deque
from pathlib import Path
from typing import Callable, Sequence

HOMEBREW_URL = "https://brew.sh"

# Wikipedia's one-line description, shown where Homebrew is offered.
HOMEBREW_DESCRIPTION = (
    "Homebrew is a free and open-source software package management system "
    "that simplifies the installation of software on Apple's operating "
    "system, macOS, as well as Linux."
)

# The official install command, exactly as brew.sh gives it.
HOMEBREW_INSTALL_COMMAND = (
    '/bin/bash -c "$(curl -fsSL '
    'https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"'
)

# Where Homebrew lives when a desktop launcher starts with a bare PATH:
# Apple silicon, then Intel.
_HOMEBREW_DIRS = ("/opt/homebrew/bin", "/usr/local/bin")


class HomebrewError(RuntimeError):
    """The install failed; `tail` holds the last lines of Homebrew's output."""

    def __init__(self, message: str, tail: str = "") -> None:
        super().__init__(message)
        self.tail = tail


def find_homebrew() -> str | None:
    if sys.platform != "darwin":
        return None
    return shutil.which("brew") or shutil.which(
        "brew", path=os.pathsep.join(_HOMEBREW_DIRS)
    )


def brew_install(
    brew: str,
    formulae: Sequence[str],
    *,
    on_line: Callable[[str], None] | None = None,
    on_start: Callable[[subprocess.Popen[str]], None] | None = None,
) -> None:
    """Run `brew install <formulae>`, reporting each line of its output.

    `on_start` receives the running process, so a caller that goes away can
    stop it. Raises `HomebrewError` when it cannot start or fails.
    """
    argv = [brew, "install", *formulae]
    try:
        process = subprocess.Popen(
            argv,
            # No TTY here: never stop for a question nobody can answer.
            env={**os.environ, "NONINTERACTIVE": "1", "HOMEBREW_NO_ENV_HINTS": "1"},
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
    except OSError as exc:
        raise HomebrewError(f"Homebrew could not start: {exc}") from exc
    if on_start:
        on_start(process)
    tail: deque[str] = deque(maxlen=12)
    assert process.stdout is not None
    for line in process.stdout:
        text = line.rstrip()
        if text:
            tail.append(text)
            if on_line:
                on_line(text)
    if process.wait() != 0:
        raise HomebrewError(
            f"`{' '.join(argv)}` failed (exit {process.returncode}).",
            "\n".join(tail),
        )
    _put_on_path(Path(brew).parent)


def _put_on_path(directory: Path) -> None:
    # Homebrew found off PATH installs off PATH too; without this the app
    # that just installed something would still not see it.
    entries = os.environ.get("PATH", "").split(os.pathsep)
    if str(directory) not in entries:
        os.environ["PATH"] = os.pathsep.join([*filter(None, entries), str(directory)])


def homebrew_version(brew: str, *, timeout: float = 10.0) -> str | None:
    """`Homebrew 4.4.1` from `brew --version`, or None when it cannot say."""
    try:
        result = subprocess.run(
            [brew, "--version"],
            capture_output=True,
            text=True,
            timeout=timeout,
            stdin=subprocess.DEVNULL,
            env={**os.environ, "HOMEBREW_NO_AUTO_UPDATE": "1"},
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if result.returncode != 0:
        return None
    first = result.stdout.strip().splitlines()[:1]
    return first[0].strip() if first else None


def installer_script() -> str:
    """The `.command` file Terminal runs: say what is happening, run the
    official installer, say what to do next, then remove itself."""
    return f"""#!/bin/bash
clear
echo "Opengrader opened this window to install Homebrew ({HOMEBREW_URL})."
echo "Homebrew's own installer runs below. When it asks for a password, type"
echo "the one you use to log in to this Mac (nothing shows while you type)."
echo
{HOMEBREW_INSTALL_COMMAND}
status=$?
echo
if [ "$status" -eq 0 ]; then
  echo "Homebrew is installed. Go back to Opengrader and press Run checks."
  echo "If Homebrew listed 'Next steps' above, they are only needed to type"
  echo "brew commands yourself; Opengrader finds Homebrew without them."
else
  echo "The Homebrew installer stopped (exit $status). Nothing in Opengrader"
  echo "changed. Read the message above, or see {HOMEBREW_URL}."
fi
rm -f "$0"
"""


def open_installer_in_terminal(
    *,
    run: Callable[..., subprocess.CompletedProcess[str]] = subprocess.run,
) -> Path:
    """Open Terminal running Homebrew's official installer (macOS only).

    A `.command` file opened with `open -a Terminal` needs no permission to
    control Terminal, unlike AppleScript. Returns the script's path; raises
    `HomebrewError` when Terminal could not be opened.
    """
    if sys.platform != "darwin":
        raise HomebrewError("Homebrew is set up from here only on a Mac.")
    import tempfile

    descriptor, name = tempfile.mkstemp(
        prefix="opengrader-install-homebrew-", suffix=".command"
    )
    script = Path(name)
    with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
        handle.write(installer_script())
    script.chmod(0o700)
    try:
        result = run(
            ["open", "-a", "Terminal", str(script)],
            capture_output=True,
            text=True,
            timeout=15,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        script.unlink(missing_ok=True)
        raise HomebrewError(f"Terminal could not be opened: {exc}") from exc
    if result.returncode != 0:
        script.unlink(missing_ok=True)
        detail = (result.stderr or result.stdout or "").strip()
        raise HomebrewError(
            "Terminal could not be opened"
            + (f": {detail}" if detail else f" (exit {result.returncode}).")
        )
    return script
