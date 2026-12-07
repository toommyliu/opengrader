from opengrader.tui.ui.screens.setup_screen import SetupScreen


def test_the_screens_the_tools_page_opens_have_outline_buttons() -> None:
    """Browse, Open AI setup, Manage providers … open screens that match it.

    The grading screen and the reports opened while grading are left out on
    purpose (button_roles docstring); a new Tools-page dialog belongs here.
    """
    import importlib

    from opengrader.tui.ui.button_roles import OutlineButtons

    screens = {
        "ai_settings": ["AISettingsScreen"],
        "answer_fill": ["AnswerFillScreen"],
        "backup": ["BackupScreen"],
        "browser_build": ["BrowserBuildScreen"],
        "cloud_consent": [
            "CloudConsentScreen",
            "CredentialConsentScreen",
            "CloudPreflightConfirmScreen",
        ],
        "course_builder": ["CourseBuilderScreen", "_AssignmentRow"],
        "course_grades": ["CourseGradesScreen"],
        "doctor": ["DoctorScreen"],
        "format_guide": ["FormatGuideScreen"],
        "grade_without_ai": ["GradeWithoutAIScreen"],
        "handoff": ["GraderPacketScreen", "MergeScreen"],
        "homebrew_setup": ["HomebrewSetupScreen"],
        "llm_eval": ["LlmEvalScreen"],
        "page_order": ["PageOrderScreen"],
        "path_picker": ["PathPickerScreen"],
        "prepare_folder": ["PrepareFolderScreen"],
        "provider": ["ProviderScreen"],
        "provider_setup": ["ProviderSetupScreen"],
        "region_map": ["RegionMapScreen"],
    }
    missing = [
        f"{module}.{name}"
        for module, names in screens.items()
        for name in names
        if not issubclass(
            getattr(
                importlib.import_module(f"opengrader.tui.ui.screens.{module}_screen"),
                name,
            ),
            OutlineButtons,
        )
    ]
    assert missing == []
    assert issubclass(SetupScreen, OutlineButtons)


def test_repository_url_matches_pyproject() -> None:
    import tomllib

    from opengrader import REPOSITORY_URL

    pyproject = __import__("pathlib").Path(__file__).resolve().parents[3] / "pyproject.toml"
    urls = tomllib.loads(pyproject.read_text())["project"]["urls"]
    assert urls["Repository"] == REPOSITORY_URL
