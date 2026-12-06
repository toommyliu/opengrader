"""The `cuts` layout job: an assistant places answers on papers cut by guessing."""

from __future__ import annotations

from pathlib import Path

import pytest

from opengrader.core.agent import AgentError
from opengrader.core.agent.layout import (
    read_layout,
)
from unit.core.test_agent_layout_cuts import _prepare, klass


# -- prepare ----------------------------------------------------------------------


def test_a_page_showing_the_name_in_large_clear_text_is_painted_or_withheld(klass: Path) -> None:
    from opengrader.core.agent.page_redaction import require_tesseract

    try:
        require_tesseract()
    except AgentError:
        pytest.skip("Tesseract is not installed")
    made = _prepare(klass, paper="smith_1")
    layout = read_layout(made.path)
    page1 = layout["papers"][0]["pages"][0]
    if page1.get("withheld"):
        assert page1["reason"] and not (made.path / "pages" / "P01-p1.png").exists()
        return
    import pytesseract
    from PIL import Image

    text = pytesseract.image_to_string(Image.open(made.path / page1["file"]), config="--psm 6").casefold()
    assert "smith" not in text and "900000001" not in text


# -- the assistant's cut -----------------------------------------------------------


# -- use --------------------------------------------------------------------------


# -- MCP and the command -------------------------------------------------------------


# -- student writing is greyed out -----------------------------------------------------------------
