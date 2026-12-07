"""`--yes-send-to-cloud` and the no-consent refusal, across every child CLI
the pipeline can invoke with a cloud AI provider selected.

Two things are checked for each CLI that can actually send to the cloud:

1. Its command accepts `--yes-send-to-cloud` (a pure parsing check —
   this is what would have caught the pipeline appending a flag no command
   declared). The one exception is the splitter: every vision call it makes
   is a whole-page read that GuardedVisionReader always keeps local, so it
   never sends anything and its parser does not accept the flag at all —
   see `test_submission_splitter_parser_does_not_accept_the_flag` and
   `test_splitter_sends_nothing_to_the_cloud_without_the_flag` below.
2. A cloud provider with no consent recorded raises CloudConsentRequired /
   CloudDisabledError from app_config.vision_reader()/text_generate()/
   ensure_ready(), and the CLI turns that into one clear line plus exit 2 —
   never a bare traceback.

No network anywhere: every case below monkeypatches the app_config call that
would reach a provider, so nothing is actually sent.
"""

from __future__ import annotations

from pathlib import Path


from opengrader.cli import (
    submission_splitter,
)
from opengrader.core import app_config
from unit.cli.test_cloud_send_gate import _GATE_CLOUD_HOST, _consented, gate_cloud_spec


# ---------------------------------------------------------------------------
# 1. every child CLI's parser accepts --yes-send-to-cloud
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# 2. missing cloud consent refuses (exit 2, one clear line) instead of a
#    traceback
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# 3. the standalone --yes-send-to-cloud pre-flight itself, exercised against
#    a real (network-free) cloud provider registration rather than a
#    monkeypatched exception — this is what would have caught
#    cli_confirm_cloud_send's signature changing out from under these calls.
# ---------------------------------------------------------------------------


def test_splitter_sends_nothing_to_the_cloud_without_the_flag(
    tmp_path: Path, gate_cloud_spec, capsys, monkeypatch
) -> None:
    """Unlike every other child CLI above, the splitter must NOT refuse here.

    Every vision call the splitter makes (page-number footers, read to
    sort pages) is a whole-page read, and GuardedVisionReader always redirects
    those to a local reader — never to the cloud host — so a splitter run
    sends nothing to the cloud and must not ask for confirmation, even with
    a consented cloud provider selected and no --yes-send-to-cloud.

    The local Ollama route is stubbed to fail (no real server needed for
    this test); the splitter's documented fallback is then the text
    layer/Tesseract. `urlopen` is stubbed to blow up loudly if anything in
    this run ever tries to reach the network, cloud or otherwise.
    """
    import fitz

    _consented(gate_cloud_spec)
    bundle = tmp_path / "scans.pdf"
    doc = fitz.open()
    for _ in range(2):
        doc.new_page(width=612, height=792)
    doc.save(str(bundle))
    doc.close()

    def _no_network(*_args, **_kwargs):
        raise AssertionError("the splitter must never open a network connection")

    monkeypatch.setattr("urllib.request.urlopen", _no_network)
    monkeypatch.setattr(
        app_config,
        "vision_reader",
        lambda *_a, **_k: (_ for _ in ()).throw(ConnectionError("no local Ollama for this test")),
    )

    # AI Setup pointing at the consented cloud host, reading handwriting on:
    # the splitter takes both from there (it has no AI flags of its own).
    from dataclasses import replace as _replace

    monkeypatch.setattr(
        submission_splitter,
        "resolved_ai",
        lambda: _replace(app_config.with_overrides(host=_GATE_CLOUD_HOST), read_handwriting=True),
    )
    # Cut every page and sort: the one path where the splitter reads page
    # numbers with a vision model.
    submission_splitter.run_cli(
        [
            "--input", str(bundle),
            "--output", str(tmp_path / "split"),
            "--split", "every-n",
            "--pages-per-submission", "1",
            "--reorder",
        ]
    )

    err = capsys.readouterr().err
    assert _GATE_CLOUD_HOST not in err
    assert "--yes-send-to-cloud" not in err
