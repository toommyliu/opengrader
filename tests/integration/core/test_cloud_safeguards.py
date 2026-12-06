"""Safeguards in app_config: cloud consent, the identity pin, credential
consent, the cloud kill switch, the egress log, and the escalate-only default.

No network anywhere: the cloud provider here is a registry record whose
factories hand back in-memory fakes.
"""

from __future__ import annotations

from dataclasses import replace

import pytest

from opengrader.core import app_config
from opengrader.core.app_config import consent
from unit.core.test_cloud_safeguards import _credential_spec, _fresh_credentials, _no_network, cloud


# ---------------------------------------------------------------------------
# A fresh install
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# Cloud consent, structurally enforced and fingerprinted
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# The identity pin — no override exists; identity crops route to a local
# reader instead, whatever the active provider is
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# The cloud kill switch
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# credential_command
# ---------------------------------------------------------------------------


def test_credential_command_runs_only_after_its_own_consent(tmp_path) -> None:
    counter = tmp_path / "runs"
    key = "cred-key-0123456789abcdef"
    spec = _credential_spec(
        tmp_path,
        f"open({str(counter)!r}, 'a').write('x'); print('  {key}  ')",
    )
    settings = app_config.AISettings(provider=spec.name)

    assert app_config.resolve_api_key(spec, environ={}, settings=settings) is None
    assert app_config.resolve_api_key(spec, environ={}) is None
    assert not counter.exists()

    settings = consent.grant_credential_consent(settings, spec)
    assert app_config.resolve_api_key(spec, environ={}, settings=settings) == key
    assert app_config.resolve_api_key(spec, environ={}, settings=settings) == key
    assert counter.read_text() == "x"  # cached per process

    from opengrader.core.llm.transport import redact

    assert key not in redact(f"error: {key}")
    # The environment variable, when set, wins over the command.
    assert (
        app_config.resolve_api_key(
            spec, environ={"CRED_CLOUD_KEY_UNSET": "from-env-000000"}, settings=settings
        )
        == "from-env-000000"
    )


def test_a_failing_command_is_redacted_in_problems(cloud, tmp_path) -> None:
    secret = "hunter2hunter2hunter2"
    spec = _credential_spec(
        tmp_path,
        "import sys; print(%r); print('denied for %s', file=sys.stderr); sys.exit(3)"
        % (secret, secret),
    )
    app_config.register_provider(spec)
    settings = consent.grant_cloud_consent(
        consent.grant_credential_consent(app_config.AISettings(provider=spec.name), spec),
        app_config.resolve(app_config.AISettings(provider=spec.name), environ={}),
    )

    resolved = app_config.resolve(settings, environ={})  # never raises
    problems = resolved.problems()

    assert resolved.api_key is None
    assert any("exited with status 3" in p for p in problems)
    assert secret not in " ".join(problems)
    with pytest.raises(app_config.AIUnavailableError) as excinfo:
        app_config.ensure_ready(resolved)
    assert secret not in str(excinfo.value)


def test_a_missing_or_slow_command_is_a_problem(cloud, tmp_path, monkeypatch) -> None:
    spec = replace(
        _credential_spec(tmp_path, ""),
        credential_command=("definitely-not-a-real-command-xyz",),
    )
    app_config.register_provider(spec)
    settings = consent.grant_credential_consent(app_config.AISettings(provider=spec.name), spec)

    resolved = app_config.resolve(settings, environ={})

    assert any("was not found" in p for p in resolved.problems())

    monkeypatch.setattr(app_config, "CREDENTIAL_COMMAND_TIMEOUT_SECONDS", 0.2)
    slow = replace(
        _credential_spec(tmp_path, "import time; time.sleep(5)"), name="cred-slow"
    )
    app_config.register_provider(slow)
    slow_settings = consent.grant_credential_consent(
        app_config.AISettings(provider=slow.name), slow
    )
    assert any(
        "did not finish" in p
        for p in app_config.resolve(slow_settings, environ={}).problems()
    )


def test_a_failing_command_whose_stderr_is_long_does_not_leak_half_a_key(
    cloud, tmp_path
) -> None:
    """stderr is cut to 200 characters for display. A key without a
    recognisable shape, cut by that limit, would no longer match the
    registered secret — so it has to be redacted before the cut."""
    secret = "Qm7Zr2Lx9Vt4Nc8Bw1Hy6Jd3Kf5Pg0Sa"
    padding = "e" * (200 - 12)
    spec = replace(
        _credential_spec(
            tmp_path,
            "import sys; print(%r); print(%r + ' ' + %r, file=sys.stderr); sys.exit(4)"
            % (secret, padding, secret),
        ),
        name="cred-long-stderr",
    )
    app_config.register_provider(spec)
    settings = consent.grant_credential_consent(app_config.AISettings(provider=spec.name), spec)

    problems = " ".join(app_config.resolve(settings, environ={}).problems())

    assert "exited with status 4" in problems
    assert secret[:10] not in problems


# ---------------------------------------------------------------------------
# escalate_only defaults on for cloud
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# Egress lines from the guards
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# Single-source wording and the data-flow report
# ---------------------------------------------------------------------------
