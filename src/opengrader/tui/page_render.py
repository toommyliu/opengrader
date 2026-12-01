from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO
from pathlib import Path

from opengrader.core.pdf_utils import draw_page_overlays, render_pdf_page
from opengrader.core.submissions.page_context import PageContextEntry

DEFAULT_PAGE_DPI = 200


@dataclass(frozen=True)
class PageRenderOutcome:
    ok: bool
    redacted: bool = False
    reason: str = ""

    def __bool__(self) -> bool:
        return self.ok


def render_page_context_png(
    pdf_path: str | Path,
    entry: PageContextEntry,
    dest: str | Path,
    *,
    dpi: int = DEFAULT_PAGE_DPI,
    redact_identity: bool = False,
    identity: tuple[str, str] | None = None,
) -> PageRenderOutcome:
    """identity: the student's (name, ID); with redact_identity, also painted
    wherever it is written on the page, not only in the labelled fields."""
    if not pdf_path:
        return PageRenderOutcome(
            False, reason="No source scan is recorded for this submission."
        )

    try:
        image, width, height = render_pdf_page(
            str(pdf_path), entry.page_number, dpi=dpi
        )
    except Exception:
        return PageRenderOutcome(
            False,
            reason=(
                f"Could not render page {entry.page_number} of the source scan."
            ),
        )

    redactions: tuple[tuple[float, float, float, float], ...] = ()
    note = ""
    if redact_identity:
        # The same painting the AI-assistant layout folders use (imported
        # here: it pulls in the agent package): the Name/ID header fields,
        # the area by every Name/ID label read every way up (a student may
        # write on the rule above the label; a sheet may be fed in upside
        # down), QR codes, and this student's own name and ID. Never over
        # the answer being graded.
        from opengrader.core.agent.page_redaction import identity_paint_boxes

        try:
            plan = identity_paint_boxes(
                image,
                protect=entry.highlights,
                identities=(identity,) if identity and any(identity) else (),
            )
        except Exception as exc:  # noqa: BLE001 - a page not checked is not shown
            plan = None
            failure = f"the identity fields could not be located ({exc.__class__.__name__})"
        else:
            failure = "" if plan.available else plan.reason
        if plan is None or not plan.available:
            return PageRenderOutcome(
                False,
                reason=(
                    "Anonymous grading hides whole pages here: "
                    f"{failure}. Turn on teacher mode (t) to view them."
                ),
            )
        redactions = plan.bands(image.size)
        note = plan.reason

    try:
        page = draw_page_overlays(
            image,
            width,
            height,
            highlights=entry.highlights,
            redactions=redactions,
        )
        buffer = BytesIO()
        page.save(buffer, format="PNG")
    except Exception:
        return PageRenderOutcome(
            False,
            reason=f"Could not render page {entry.page_number} of the source scan.",
        )

    Path(dest).write_bytes(buffer.getvalue())
    return PageRenderOutcome(True, redacted=bool(redactions), reason=note)
