from pathlib import Path


from opengrader.tui.ui.screens import PathPickerScreen


def test_picker_defaults_to_home_directory() -> None:
    picker = PathPickerScreen(title="Choose a file", mode="file")
    assert picker._start_path == Path.home()


def test_picker_falls_back_to_home_for_missing_start_path() -> None:
    picker = PathPickerScreen(
        title="Choose a file",
        mode="file",
        start_path=Path("/does/not/exist"),
    )
    assert picker._start_path == Path.home()
