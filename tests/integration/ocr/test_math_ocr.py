from __future__ import annotations


import pytest

from opengrader.core.ocr import math_ocr


def test_a_backend_without_llm_math_says_it_does_nothing(
    monkeypatch, tmp_path, capsys
):
    from opengrader.cli import submission_extractor

    monkeypatch.setattr(math_ocr, "pix2tex_installed", lambda: True)
    (tmp_path / "a.pdf").write_bytes(b"%PDF-1.4\n")

    with pytest.raises(SystemExit):
        submission_extractor.run_cli(
            [
                "--input", str(tmp_path / "a.pdf"),
                "--output", str(tmp_path / "out"),
                "--math-backend", "pix2tex",
            ]
        )
    assert "does nothing without --llm-math" in capsys.readouterr().err
