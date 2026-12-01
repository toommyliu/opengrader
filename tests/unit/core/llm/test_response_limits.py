"""Every AI text request carries a reply-length limit, and a reply cut off at
that limit is an error, never half a JSON object parsed as an answer.

No network: the dialect paths fake `transport.send_json`, the Pydantic AI
path installs a `FunctionModel`, and `text_generate` runs against a
registered fake provider.
"""

from __future__ import annotations

import json

import pytest

from opengrader.core import app_config
from opengrader.core.grading.llm_grader import GRADE_SUGGESTION_MAX_TOKENS
from opengrader.core.grading.rubric_draft import RUBRIC_DRAFT_MAX_TOKENS
from opengrader.core.llm import dialect_client, ollama_transport, usage
from opengrader.core.llm.dialects import get_dialect
from opengrader.core.llm.errors import LLMError, ResponseTooLong
from opengrader.core.qa_file.answer_suggest import (
    MAX_ANSWER_SUGGEST_TOKENS,
    answer_suggest_max_tokens,
)


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    def _refuse(*_args, **_kwargs):
        raise AssertionError("a response-limit test tried to use the network")

    monkeypatch.setattr("urllib.request.urlopen", _refuse)


# ---------------------------------------------------------------------------
# Each wire shape reports a cut-off reply its own way
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("dialect", "cut_off", "finished"),
    [
        ("ollama", {"response": "{", "done_reason": "length"}, {"response": "{}", "done_reason": "stop"}),
        (
            "openai-chat",
            {"choices": [{"message": {"content": "{"}, "finish_reason": "length"}]},
            {"choices": [{"message": {"content": "{}"}, "finish_reason": "stop"}]},
        ),
        (
            "anthropic-messages",
            {"content": [{"type": "text", "text": "{"}], "stop_reason": "max_tokens"},
            {"content": [{"type": "text", "text": "{}"}], "stop_reason": "end_turn"},
        ),
    ],
)
def test_each_dialect_recognises_its_own_cut_off_reply(dialect, cut_off, finished) -> None:
    shape = get_dialect(dialect)
    assert shape.reply_truncated(cut_off) is True
    assert shape.reply_truncated(finished) is False
    # A body without the field (an older server, a gateway) is not treated as cut off.
    assert shape.reply_truncated({}) is False


def _dialect_config(**kwargs) -> dialect_client.DialectConfig:
    return dialect_client.DialectConfig(
        dialect="openai-chat", host="https://api.example/v1", model="m", max_attempts=1, **kwargs
    )


def test_dialect_client_sends_the_limit_and_refuses_a_cut_off_reply(monkeypatch) -> None:
    sent: list[dict] = []

    def fake_send_json(**kwargs):
        sent.append(kwargs["payload"])
        return {
            "choices": [{"message": {"content": '{"rubric_labels": ["Cor'}, "finish_reason": "length"}],
            "usage": {"prompt_tokens": 40, "completion_tokens": 300},
        }

    monkeypatch.setattr("opengrader.core.llm.dialect_client.transport.send_json", fake_send_json)

    with pytest.raises(ResponseTooLong) as caught:
        dialect_client.generate(config=_dialect_config(), prompt="grade", num_predict=300)

    assert sent[0]["max_tokens"] == 300
    assert "300-token limit" in str(caught.value)
    assert isinstance(caught.value, LLMError)  # every caller's existing except clause
    # The tokens were spent, so the cost accounting still sees them.
    assert usage.take_last() == (40, 300)


def test_dialect_client_returns_a_finished_reply(monkeypatch) -> None:
    monkeypatch.setattr(
        "opengrader.core.llm.dialect_client.transport.send_json",
        lambda **_k: {"choices": [{"message": {"content": "{}"}, "finish_reason": "stop"}]},
    )
    assert dialect_client.generate(config=_dialect_config(), prompt="grade") == "{}"


def test_ollama_raw_path_refuses_a_cut_off_reply(monkeypatch) -> None:
    monkeypatch.setattr(
        "opengrader.core.llm.ollama_transport.transport.send_json",
        lambda **_k: {"response": '{"answers": [', "done_reason": "length"},
    )
    with pytest.raises(ResponseTooLong):
        ollama_transport.generate_raw(
            host="http://127.0.0.1:11434",
            model="m",
            prompt="p",
            num_predict=64,
            timeout_seconds=1,
            error_factory=LLMError,
        )


# ---------------------------------------------------------------------------
# The Pydantic AI backend (cloud manifests)
# ---------------------------------------------------------------------------


def test_pydantic_ai_sends_max_tokens_and_refuses_a_cut_off_reply(monkeypatch) -> None:
    pytest.importorskip("pydantic_ai")
    from pydantic_ai.messages import ModelResponse, TextPart
    from pydantic_ai.models.function import AgentInfo, FunctionModel
    from pydantic_ai.usage import RequestUsage

    from opengrader.core.llm import pydantic_ai_client as pac

    seen: list[dict] = []

    def func(messages, info: AgentInfo) -> ModelResponse:
        seen.append(dict(info.model_settings or {}))
        return ModelResponse(
            parts=[TextPart(content="a reply that ran out of roo")],
            usage=RequestUsage(input_tokens=12, output_tokens=64),
            finish_reason="length",
        )

    monkeypatch.setattr(pac, "build_model", lambda config: FunctionModel(func))
    # Several attempts allowed: a cut-off reply must still not be retried,
    # because the same limit would cut it off again at the same cost.
    config = pac.PydanticAIConfig(model="anthropic:claude-haiku-4-5", max_attempts=4)

    with pytest.raises(ResponseTooLong) as caught:
        pac.generate(config=config, prompt="grade", num_predict=64)

    assert len(seen) == 1
    assert seen[0]["max_tokens"] == 64
    assert "64-token limit" in str(caught.value)
    assert usage.take_last() == (12, 64)


def test_pydantic_ai_truncated_structured_output_is_reported_as_too_long(monkeypatch) -> None:
    pytest.importorskip("pydantic_ai")
    from pydantic_ai.messages import ModelResponse, ToolCallPart
    from pydantic_ai.models.function import AgentInfo, FunctionModel

    from opengrader.core.llm import pydantic_ai_client as pac

    calls: list[int] = []

    def func(messages, info: AgentInfo) -> ModelResponse:
        calls.append(1)
        tool = info.output_tools[0].name
        return ModelResponse(
            parts=[ToolCallPart(tool_name=tool, args='{"rubric_labels": ["Cor')],
            finish_reason="length",
        )

    monkeypatch.setattr(pac, "build_model", lambda config: FunctionModel(func))
    config = pac.PydanticAIConfig(model="anthropic:claude-haiku-4-5", max_attempts=4)

    with pytest.raises(ResponseTooLong):
        pac.generate(
            config=config,
            prompt="grade",
            response_schema={"type": "object", "properties": {"rubric_labels": {"type": "array"}}},
            num_predict=32,
        )
    assert len(calls) == 1


# ---------------------------------------------------------------------------
# text_generate: every grading-text request is capped, per task
# ---------------------------------------------------------------------------


@pytest.fixture
def capturing_provider():
    original = app_config.registered_providers()
    limits: list[int | None] = []

    def _generate_factory(resolved, *, response_format=None, max_tokens=None):
        limits.append(max_tokens)
        return lambda prompt: "{}"

    spec = app_config.ProviderSpec(
        name="limit-capture",
        label="Limit capture",
        summary="Test-only local provider.",
        default_host="http://127.0.0.1:9",
        default_vision_model="v",
        default_text_model="t",
        setup_hint="",
        text_generate_factory=_generate_factory,
        supports_model_listing=False,
        dialect="openai-chat",
    )
    app_config.register_provider(spec)
    try:
        yield app_config.resolve(app_config.AISettings(provider=spec.name), environ={}), limits
    finally:
        app_config._REGISTRY.clear()
        for spec_ in original:
            app_config.register_provider(spec_)


def test_text_generate_passes_the_task_limit_to_the_provider(capturing_provider) -> None:
    resolved, limits = capturing_provider
    generate = app_config.text_generate(resolved, max_tokens=RUBRIC_DRAFT_MAX_TOKENS)
    assert limits == [RUBRIC_DRAFT_MAX_TOKENS]
    assert generate.max_tokens == RUBRIC_DRAFT_MAX_TOKENS


def test_text_generate_without_a_limit_still_sends_one(capturing_provider) -> None:
    resolved, limits = capturing_provider
    generate = app_config.text_generate(resolved)
    assert limits == [app_config.DEFAULT_TEXT_MAX_TOKENS]
    assert generate.max_tokens == app_config.DEFAULT_TEXT_MAX_TOKENS


def test_local_ollama_text_path_sends_the_limit(monkeypatch) -> None:
    seen: list[int | None] = []

    def fake_generate(*, prompt, config, response_format=None, num_predict=None, **_kwargs):
        seen.append(num_predict)
        return "{}"

    monkeypatch.setattr("opengrader.core.llm.generate", fake_generate)
    resolved = app_config.resolve(app_config.AISettings(provider="ollama"), environ={})

    app_config.text_generate(resolved, max_tokens=GRADE_SUGGESTION_MAX_TOKENS)("grade")

    assert seen == [GRADE_SUGGESTION_MAX_TOKENS]


def test_pydantic_manifest_text_path_sends_the_limit(monkeypatch) -> None:
    pytest.importorskip("pydantic_ai")
    from opengrader.core.app_config import manifests

    seen: list[int | None] = []

    def fake_generate(*, config, prompt, response_schema=None, num_predict=None, **_kwargs):
        seen.append(num_predict)
        return "{}"

    monkeypatch.setattr("opengrader.core.llm.pydantic_ai_client.generate", fake_generate)
    monkeypatch.setattr(manifests, "_pydantic_ai_text_config", lambda resolved: object())

    manifests._pydantic_ai_text_generate(object(), max_tokens=777)("grade")

    assert seen == [777]


def test_answer_suggestion_limit_grows_with_the_key_and_stops_at_a_ceiling() -> None:
    assert answer_suggest_max_tokens(1) < answer_suggest_max_tokens(40)
    assert answer_suggest_max_tokens(10_000) == MAX_ANSWER_SUGGEST_TOKENS
    # Room for a short answer per question, written a few ways.
    assert answer_suggest_max_tokens(40) >= 40 * 60


def test_latency_probe_counts_a_cut_off_reply_as_an_answer() -> None:
    """The probe asks for 8 tokens only to time the model; hitting that limit
    is the expected outcome, not a failure."""
    resolved = app_config.resolve(app_config.AISettings(provider="ollama"), environ={})

    def cut_off(**_kwargs):
        raise ResponseTooLong("Ollama: the reply was cut off")

    measurement = app_config.measure_generate_latency(resolved, generate=cut_off)

    assert not measurement.error
    assert measurement.seconds is not None


# ---------------------------------------------------------------------------
# The cost pre-flight uses the limits as a ceiling
# ---------------------------------------------------------------------------


def test_preflight_statement_states_the_worst_case_cost() -> None:
    from opengrader.core.cloud_preflight import CloudPreflight

    preflight = CloudPreflight(
        provider_label="Acme",
        host="api.acme.example",
        counts={"graded-text": 10},
        estimated_cost=0.12,
        cost_basis="a conservative estimate",
        cost_ceiling=0.85,
    )
    text = preflight.statement()
    assert "$0.12" in text
    assert "at most $0.85" in text
    assert json.loads(json.dumps(preflight.to_dict()))["cost_ceiling"] == 0.85


def test_plan_cloud_egress_bounds_output_cost_by_the_answer_read_limit(tmp_path) -> None:
    import fitz

    from opengrader.core.app_config import consent
    from opengrader.core.cloud_preflight import plan_cloud_egress
    from opengrader.core.ocr.vision_prompts import ANSWER_READ_MAX_TOKENS
    from opengrader.core.pipeline import LlmOptions, PipelineRequest

    original = app_config.registered_providers()
    spec = app_config.ProviderSpec(
        name="limit-cloud",
        label="Limit Cloud",
        summary="Test-only cloud provider.",
        default_host="https://api.limit.example/v1",
        default_vision_model="v",
        default_text_model="t",
        setup_hint="",
        api_key_env="LIMIT_KEY",
        supports_model_listing=False,
        dialect="openai-chat",
        pricing=app_config.ProviderPricing(input_per_mtok=3.0, output_per_mtok=15.0),
    )
    app_config.register_provider(spec)
    try:
        settings = app_config.AISettings(provider=spec.name, read_handwriting=True)
        settings = consent.grant_cloud_consent(settings, app_config.resolve(settings, environ={}))
        resolved = app_config.resolve(settings, environ={})

        scan = tmp_path / "split"
        scan.mkdir()
        for name in ("submission-0001.pdf", "submission-0002.pdf"):
            doc = fitz.open()
            doc.new_page()
            doc.save(str(scan / name))
            doc.close()
        qa = tmp_path / "qa.md"
        qa.write_text(
            "---\ntitle: T\n---\n\n- (1 points) Q1\n  **Correct** A\n"
            "- (1 points) Q2\n  **Correct** B\n",
            encoding="utf-8",
        )
        request = PipelineRequest(
            scan=scan,
            output_dir=tmp_path / "cohort",
            qa_file=qa,
            llm=LlmOptions(read_handwriting=True),
        )

        preflight = plan_cloud_egress(request, resolved)
    finally:
        app_config._REGISTRY.clear()
        for spec_ in original:
            app_config.register_provider(spec_)

    assert preflight.counts == {"answer-image": 4}
    # Input is the same estimate; output is every reply at its full limit.
    expected = (4 * 1200 * 3.0 + 4 * ANSWER_READ_MAX_TOKENS * 15.0) / 1_000_000
    assert preflight.cost_ceiling == pytest.approx(expected, abs=0.005)
    assert preflight.cost_ceiling >= preflight.estimated_cost
    assert "at most $" in preflight.statement()
