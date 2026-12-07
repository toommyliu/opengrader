"""The `split` layout job: an assistant says where each paper starts in a scan."""

from __future__ import annotations

from pathlib import Path

import pytest

from opengrader.core.agent import AgentError
from opengrader.core.agent.layout import (
    read_layout,
)
from unit.core.test_agent_layout_split import _prepare, klass


# -- prepare ----------------------------------------------------------------------


# -- set and check -------------------------------------------------------------------


# -- preview -----------------------------------------------------------------------------


# -- review and use ----------------------------------------------------------------------


# -- sections ----------------------------------------------------------------------------------


# -- MCP and the command ------------------------------------------------------------------------


# -- the real redaction ----------------------------------------------------------------------------


def test_the_real_redaction_leaves_no_readable_name(klass: Path) -> None:
    from opengrader.core.agent.page_redaction import require_tesseract

    try:
        require_tesseract()
    except AgentError:
        pytest.skip("Tesseract is not installed")
    import pytesseract
    from PIL import Image

    made = _prepare(klass)
    layout = read_layout(made.path)
    page = layout["pages"][0]
    if page.get("withheld"):
        assert page["reason"] and not (made.path / "pages" / "page-0001.png").exists()
        return
    text = pytesseract.image_to_string(Image.open(made.path / page["file"]), config="--psm 6").casefold()
    assert "smith" not in text and "900000001" not in text


# -- student writing is greyed out -----------------------------------------------------------------
