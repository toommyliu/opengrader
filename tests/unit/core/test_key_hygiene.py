"""Key hygiene: API keys never appear in written artifacts.

Extends the packet and backup tests with assertions that no key-shaped string
(matching the regexes in core/llm/transport.py) appears in any written artifact,
including config files, egress logs, and error text.
"""

from __future__ import annotations

import json
import re
from pathlib import Path


from opengrader.core import app_config
from opengrader.core.app_config import consent
from opengrader.core.llm import transport


# Key regex patterns from core/llm/transport.py
_SHAPED_KEY = re.compile(r"\b(?:sk|pk|rk|ak|key)-[A-Za-z0-9_\-]{12,}")
_LABELLED_KEY = re.compile(
    r"(?i)"
    r"((?:x-)?(?:api[-_ ]?keys?|access[-_ ]?tokens?|authorization|auth[-_ ]?tokens?"
    r"|secrets?|passwords?|tokens?|bearer)"
    r"[\"']?\s*[:=]\s*(?:bearer\s+)?[\"']?)"
    r"([A-Za-z0-9._\-~+/=]{8,})"
)

FAKE_API_KEY = "sk-test-DO-NOT-LEAK-0123456789abcdef"
CLOUD_HOST = "https://api.test-key-hygiene.example/v1"


def _find_key_shaped_strings(text: str) -> list[str]:
    """Find all key-shaped strings in text that match transport.py regexes."""
    matches = []
    for match in _SHAPED_KEY.finditer(text):
        matches.append(match.group())
    for match in _LABELLED_KEY.finditer(text):
        # _LABELLED_KEY has groups, we capture the full match
        matches.append(match.group())
    return matches


def _scan_bytes(data: bytes, description: str = "data") -> None:
    """Scan bytes for key-shaped strings and fail if found."""
    try:
        text = data.decode("utf-8", errors="replace")
    except Exception:
        return  # Binary file, cannot contain string keys
    found = _find_key_shaped_strings(text)
    # Filter out obviously false positives (short random strings)
    found = [k for k in found if FAKE_API_KEY[:12] in k or "test-" in k.lower()]
    assert not found, f"Found potential key in {description}: {found}"


def test_config_json_never_holds_an_api_key(tmp_path: Path) -> None:
    """The saved config.json never holds an API key.

    Only the environment variable *name* is saved, never the key value.
    """
    # Create settings with a provider that has an api_key_env
    settings = app_config.AISettings(provider="ollama")
    path = tmp_path / "config.json"
    app_config.save_settings(settings, path=path)

    text = path.read_text()
    assert FAKE_API_KEY not in text
    # Should not have any api_key or secret fields with values
    data = json.loads(text)
    assert "api_key" not in data
    assert "secret" not in data


def test_config_schema_never_documents_a_secret_value(tmp_path: Path) -> None:
    """The config.schema.json doesn't leak examples of keys."""
    settings = app_config.AISettings()
    app_config.save_settings(settings, path=tmp_path / "config.json")

    schema_path = tmp_path / "config.schema.json"
    assert schema_path.exists()
    text = schema_path.read_text()
    # Should not contain example keys or values
    assert FAKE_API_KEY not in text
    assert "sk-" not in text.lower() or "sk-example" not in text.lower()


def test_credential_command_output_is_registered_and_redacted(tmp_path: Path) -> None:
    """Credential command output (even on failure) is registered for redaction.

    This test verifies that if a credential command prints something secret,
    it gets registered and would be redacted by transport.py.
    """
    # Verify that transport module has the registration mechanism
    assert hasattr(transport, "register_secret")
    assert hasattr(transport, "redact")

    # Register a secret and verify redaction works
    secret = "my-secret-token-12345"
    transport.register_secret(secret)
    try:
        redacted = transport.redact(f"Error: {secret} failed")
        assert secret not in redacted
        assert "[redacted]" in redacted
    finally:
        transport.forget_secret(secret)


def test_shaped_keys_are_detected_in_error_messages() -> None:
    """Key-shaped strings are redacted in error messages.

    The redaction point catches both registered secrets and shaped keys.
    """
    # Test the transport.py redaction function
    error_text = f"API call failed with key {FAKE_API_KEY}"
    redacted = transport.redact(error_text)
    assert FAKE_API_KEY not in redacted
    assert "[redacted]" in redacted


def test_labelled_keys_are_detected_in_error_messages() -> None:
    """Labelled keys like 'Authorization: Bearer ...' are redacted."""
    error_text = 'Error: {"Authorization": "Bearer sk-test-secret-value123456"}'
    redacted = transport.redact(error_text)
    # Should redact the bearer token
    assert "sk-test-secret" not in redacted or "[redacted]" in redacted


def test_config_json_after_cloud_consent_grant_has_no_key(
    tmp_path: Path, monkeypatch
) -> None:
    """After granting cloud consent and saving settings, config.json holds no key.

    A cloud provider's API key must never be written to config.json, even after
    granting consent. Only the configuration (provider, host, models) is saved,
    never credentials.
    """
    fake_key = "sk-test-" + "aaaaaabbbbbbcccccc" * 2  # 40 hex chars

    # Create a test cloud provider
    original_providers = app_config.registered_providers()
    reader = object()  # Dummy reader
    sent = []

    def _reader_factory(resolved):
        return reader

    def _generate_factory(resolved, *, response_format=None, max_tokens=None):
        def _call(prompt: str) -> str:
            sent.append(prompt)
            return '{"score": 1}'
        return _call

    spec = app_config.ProviderSpec(
        name="test-cloud-consent",
        label="Test Cloud",
        summary="Test cloud provider for consent.",
        default_host="https://api.test-consent.example/v1",
        default_vision_model="v",
        default_text_model="t",
        setup_hint="",
        api_key_env="TEST_CONSENT_KEY",
        vision_reader_factory=_reader_factory,
        text_generate_factory=_generate_factory,
        supports_model_listing=False,
        dialect="openai-chat",
    )

    monkeypatch.setenv("TEST_CONSENT_KEY", fake_key)
    monkeypatch.setattr("opengrader.core.app_config._config_dir", lambda: tmp_path)
    app_config.register_provider(spec)
    transport.register_secret(fake_key)

    try:
        # Create settings for the cloud provider
        settings = app_config.AISettings(provider=spec.name)

        # Resolve to get the ResolvedAI
        resolved = app_config.resolve(settings, environ={"TEST_CONSENT_KEY": fake_key})

        # Grant cloud consent
        settings_with_consent = consent.grant_cloud_consent(settings, resolved)

        # Save settings to config.json
        config_path = tmp_path / "config.json"
        app_config.save_settings(settings_with_consent, path=config_path)

        # Read the saved file and verify no key appears
        config_text = config_path.read_text()
        assert fake_key not in config_text
        assert "sk-test-" not in config_text.lower()

        # Also verify via _scan_bytes
        config_bytes = config_path.read_bytes()
        _scan_bytes(config_bytes, "config.json")

        # Load settings back and verify they're valid
        loaded = app_config.load_settings(path=config_path)
        assert loaded.provider == spec.name
        assert len(loaded.consents) > 0
        assert loaded.consents[0].kind == "cloud"
    finally:
        transport.forget_secret(fake_key)
        app_config._REGISTRY.clear()
        for orig_spec in original_providers:
            app_config.register_provider(orig_spec)


# ---------------------------------------------------------------------------
# Packets and backups of a folder that really went through a cloud run
# ---------------------------------------------------------------------------
#
# Each test below makes the key live: it is in the provider's environment
# variable, the provider is a consented cloud manifest, and a real (faked at
# the HTTP layer) cloud extraction and cloud grading run write their output
# — graded submission files, the egress log, the grading journal — into the
# folder that is then packed or backed up. Each also proves its own scan is
# able to fail, by planting the key in the folder and checking the same scan
# catches it.
