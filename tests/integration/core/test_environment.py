from __future__ import annotations

import pytest

from opengrader.core.environment import (
    OllamaProbe,
    ToolProbe,
)
from unit.core.test_environment import FakeResolvedAI


def test_build_report_includes_ai_features_when_ai_is_given() -> None:
    from opengrader.core.environment import build_environment_report

    resolved = FakeResolvedAI(read_handwriting=True)
    report = build_environment_report(
        vision_model="qwen2.5vl:7b",
        text_model="qwen2.5vl:7b",
        ollama_host="http://127.0.0.1:11434",
        check_graphics=False,
        ai=resolved,  # type: ignore[arg-type]
        time_ai=False,
    )
    check_names = [check.name for check in report.checks]
    assert "AI features" in check_names


def test_build_report_excludes_latency_when_time_ai_is_false() -> None:
    from opengrader.core.environment import build_environment_report

    resolved = FakeResolvedAI(read_handwriting=True)
    report = build_environment_report(
        vision_model="qwen2.5vl:7b",
        text_model="qwen2.5vl:7b",
        ollama_host="http://127.0.0.1:11434",
        check_graphics=False,
        ai=resolved,  # type: ignore[arg-type]
        time_ai=False,
    )
    check_names = [check.name for check in report.checks]
    assert "AI response time" not in check_names


def test_build_report_without_ai_has_no_ai_checks() -> None:
    from opengrader.core.environment import build_environment_report

    report = build_environment_report(
        vision_model="qwen2.5vl:7b",
        text_model="qwen2.5vl:7b",
        ollama_host="http://127.0.0.1:11434",
        check_graphics=False,
        ai=None,
        time_ai=False,
    )
    check_names = [check.name for check in report.checks]
    assert "AI features" not in check_names
    assert "AI response time" not in check_names


# ---------------------------------------------------------------------------
# evaluate_provider branches on kind, cloud never probes Ollama
# ---------------------------------------------------------------------------


def test_local_provider_probes_the_ollama_host_argument_not_the_resolved_host(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Regression: `build_environment_report`'s local path must keep using its
    own `ollama_host`/`vision_model`/`text_model` arguments (what doctor's
    `--ollama-host`/`--ollama-model`/`--llm-model` flags feed it), exactly as
    before the cloud branch was added — not fields read off the resolved AI."""
    import opengrader.core.environment as environment
    from opengrader.core.environment import build_environment_report

    seen: dict = {}

    def fake_probe_ollama(host: str, **kwargs) -> OllamaProbe:
        seen["host"] = host
        return OllamaProbe(host=host, reachable=True, models=())

    monkeypatch.setattr(environment, "probe_ollama", fake_probe_ollama)

    resolved = FakeResolvedAI(
        kind="local",
        host="http://this-should-not-be-used:11434",
        vision_model="resolved-vision-model",
        text_model="resolved-text-model",
    )

    report = build_environment_report(
        vision_model="argument-vision-model",
        text_model="argument-text-model",
        ollama_host="http://argument-host:11434",
        check_graphics=False,
        ai=resolved,  # type: ignore[arg-type]
        time_ai=False,
    )

    assert seen["host"] == "http://argument-host:11434"
    by_name = {check.name: check for check in report.checks}
    assert by_name["Ollama vision model (optional)"].fix == "ollama pull argument-vision-model"


# --- Homebrew (optional, Mac only) -------------------------------------------


def _quiet_report(monkeypatch: pytest.MonkeyPatch, *, platform: str, brew: ToolProbe):
    import opengrader.core.environment as environment
    from opengrader.core.environment import build_environment_report

    monkeypatch.setattr(environment.sys, "platform", platform)
    monkeypatch.setattr(
        environment,
        "probe_ollama",
        lambda host, **kwargs: OllamaProbe(host=host, reachable=False, error="off"),
    )
    probed: list[bool] = []

    def probe() -> ToolProbe:
        probed.append(True)
        return brew

    monkeypatch.setattr(environment, "probe_homebrew", probe)
    report = build_environment_report(
        vision_model="v", text_model=None, ollama_host="http://h:1", check_graphics=False
    )
    return report, probed


def test_a_mac_report_has_the_homebrew_row_right_after_tesseract(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from opengrader.core.environment import HOMEBREW_CHECK_NAME, TESSERACT_CHECK_NAME

    report, probed = _quiet_report(
        monkeypatch, platform="darwin", brew=ToolProbe(found=False)
    )

    names = [check.name for check in report.checks]
    assert probed == [True]
    assert names[names.index(TESSERACT_CHECK_NAME) + 1] == HOMEBREW_CHECK_NAME
    assert all(check.name != HOMEBREW_CHECK_NAME for check in report.broken)


def test_homebrew_is_not_checked_off_a_mac(monkeypatch: pytest.MonkeyPatch) -> None:
    from opengrader.core.environment import HOMEBREW_CHECK_NAME

    report, probed = _quiet_report(
        monkeypatch, platform="linux", brew=ToolProbe(found=False)
    )

    assert probed == []
    assert HOMEBREW_CHECK_NAME not in [check.name for check in report.checks]
