from __future__ import annotations

import json
import subprocess
import sys


def test_importing_cli_main_pulls_in_no_heavy_dependency() -> None:
    probe = (
        "import opengrader.cli.main, sys; "
        "print('cv2' in sys.modules); "
        "print('fitz' in sys.modules); "
        "print('numpy' in sys.modules); "
        "print('textual' in sys.modules); "
        "print('matplotlib' in sys.modules)"
    )
    result = subprocess.run(
        [sys.executable, "-c", probe],
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert result.returncode == 0, result.stderr

    names = ("cv2", "fitz", "numpy", "textual", "matplotlib")
    loaded = dict(zip(names, (line.strip() == "True" for line in result.stdout.splitlines())))
    heavy_and_loaded = [name for name in names if loaded[name]]
    assert heavy_and_loaded == [], f"importing opengrader.cli.main pulled in: {heavy_and_loaded}"


def test_completion_offers_only_listed_commands_without_loading_them() -> None:
    probe = (
        "import json, sys; "
        "from click.shell_completion import ShellComplete; "
        "from opengrader.cli.main import cli; "
        "items = ShellComplete(cli, {}, 'opengrader', '_OPENGRADER_COMPLETE').get_completions([], ''); "
        "print(json.dumps({'names': [item.value for item in items], 'loaded': sorted("
        "name for name in sys.modules "
        "if name.startswith('opengrader.cli.') and name != 'opengrader.cli.main')}))"
    )
    result = subprocess.run(
        [sys.executable, "-c", probe],
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert result.returncode == 0, result.stderr

    completion = json.loads(result.stdout)
    assert "tui" in completion["names"] and "classic" in completion["names"]
    assert "claim" not in completion["names"]
    assert completion["loaded"] == []
