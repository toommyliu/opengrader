"""Layout job 2, `split`: an assistant says where each paper starts in the scan.

Opengrader cuts a scan of many students' papers into one PDF each, mostly by
the page numbers printed on the pages. When a scan cannot show that (no page
numbers read, scratch sheets mixed in, a paper with a missing page), the
teacher's AI assistant can *look at* the pages and mark where each paper
begins. The mark is a **split plan** (`core/pages/split_plan.py`); the split
stage cuts the scan by it.

A scan page shows student work, so the folder is built with care:

* every page is numbered by the PDF the split stage cuts
  (`pipeline.split_input_pdf`) and rendered; every patch of student writing
  on it is painted as a grey block (`writing_mask`: the print is learned
  from the blank template or from the other copies of the page, and
  whatever else is inked is writing), then the page goes through
  `page_redaction.redact_pages` (names, IDs, QR codes painted out, or the
  page withheld). A page whose print cannot be told from writing (fewer
  than three copies and no template) gets `page_redaction` alone, and
  `layout.json` and the teacher's notes say which pages and why;
* `layout.json` carries facts about pages (which page number Opengrader read,
  whether the page matched a printed page, whether it is blank, which paper
  the current split puts it in), never a name, an ID or a QR code's payload;
* where the scan is, its content hash and which section it is live only in
  the class folder's record, so `use` can tell a scan replaced since.

The assistant writes the whole list of starts (`set_starts`); `use` (teacher)
saves it as the accepted plan and does nothing else: the next run cuts the
scan by it. It never runs the pipeline.
"""

from __future__ import annotations

import json
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import TYPE_CHECKING, Any

from opengrader.core.pages.split_plan import (
    SplitPlan,
    describe_plan,
    paper_ranges,
    scan_digest,
    validate_starts,
    write_split_plan,
)

from .answer_key import _assert_no_student
from .common import KIND_LAYOUT, AgentError, find_packet_root
from .layout import (
    PAGES_DIRNAME,
    ApplyContext,
    ApplyResult,
    Prepared,
    PrepareContext,
    Purpose,
    Validation,
    edit_proposal,
    register_purpose,
)
from .page_redaction import class_identities, describe_check, redact_pages, require_tesseract
from .writing_mask import MIN_COPIES, ScanPrint, class_templates

if TYPE_CHECKING:  # pragma: no cover
    import click

__all__ = ["PURPOSE", "PAGE_DPI", "PAGE_MAX_SIDE", "set_starts"]

PURPOSE = "split"
# Enough to see the layout, a page number and a header; small enough that
# handwriting elsewhere on the page is hard to read.
PAGE_DPI = 150
PAGE_MAX_SIDE = 1000
# Pages rendered and redacted together: bounds memory on a 200-page scan.
_BATCH = 16
# A page with less ink than this (fraction of dark pixels) is called blank.
_BLANK_INK = 0.002
_THUMB_HEIGHT = 320
_SHEET_COLUMNS = 8
_NOTE_LIMIT = 2000


# -- which scan -----------------------------------------------------------------


def _page_name(number: int) -> str:
    return f"page-{number:04d}.png"


def _scan_for(class_folder: Path, section: str) -> tuple[Any, Path]:
    """(the request that cuts this scan, the scan), or refuse in plain words."""
    from opengrader.core.pipeline import section_requests, split_input_pdf
    from opengrader.core.pipeline_settings import request_for_class_folder

    try:
        request = request_for_class_folder(class_folder)
        sections = section_requests(request)
    except (ValueError, OSError) as exc:
        raise AgentError(str(exc)) from exc
    if sections:
        names = [item.section for item in sections]
        wanted = [item for item in sections if item.section.casefold() == section.strip().casefold()] if section else []
        if not wanted:
            if section:
                raise AgentError(f"no section {section!r}; the sections are: {', '.join(names)}")
            raise AgentError(f"this class has one scan per section; say which with --section ({', '.join(names)})")
        request = wanted[0]
    elif section:
        raise AgentError("this class has one scan, not one per section; leave out --section")
    scan = split_input_pdf(request)
    if scan is None:
        raise AgentError(
            "there is no scan for Opengrader to cut here: the papers are already one PDF each (or came from Canvas), "
            "so there is no split to mark."
        )
    return request, scan


def _refuse_if_read(request: Any) -> None:
    """The pipeline refuses a plan once extraction read this split; say so first."""
    from opengrader.core.pipeline import _split_already_read

    if _split_already_read(request):
        raise AgentError(
            "these papers have already been read, and cutting the scan again now would read new files over papers that "
            "may be graded. To mend a paper that was cut wrong, join it with its neighbour: press shift+X on it in the "
            "grading app, or run opengrader merge-submissions."
        )


def _roster(class_folder: Path) -> list[tuple[str, str]]:
    # Every roster file the folder has, even two that disagree: for
    # redaction a name left out of the search is a name left on the page.
    return class_identities(class_folder)


# -- what Opengrader already knows about the pages ---------------------------------


def _catalog_facts(split_dir: Path, page_count: int) -> tuple[dict[int, dict], str]:
    """page -> what Opengrader read, from the split's page catalog, and why
    help is asked (its own words) when it can tell."""
    from opengrader.core.pages.catalog import CATALOG_DIRNAME, load_catalog
    from opengrader.core.pages.split import unclear_starts

    try:
        catalog = load_catalog(split_dir / CATALOG_DIRNAME)
    except (OSError, ValueError, KeyError):
        return {}, ""
    reason = unclear_starts(catalog) or ""
    if len(catalog.matches) != page_count:
        return {}, reason
    facts: dict[int, dict] = {}
    for number, match in enumerate(catalog.matches, start=1):
        group = catalog.groups.get(match.group) if match.group else None
        entry: dict[str, Any] = {"matched_printed_page": group is not None}
        if group is not None and group.page_number is not None:
            entry["printed_page"] = group.page_number
        if match.code is not None and match.code.page is not None:
            entry["qr_page"] = match.code.page
        facts[number] = entry
    return facts, reason


def _split_pdfs(split_dir: Path) -> list[Path]:
    if not split_dir.is_dir():
        return []
    return sorted(p for p in split_dir.glob("*.pdf") if not p.name.startswith("._"))


def _current_split(split_dir: Path, page_count: int) -> dict:
    """Which scan pages each current split PDF holds, when that can be told.

    The splitter writes its PDFs in scan order and keeps every page of the
    scan, so the lengths add up to the scan's page count and the papers are
    consecutive runs of pages. When they do not add up (a page was set aside,
    or the folder is from another scan), nothing is guessed.
    """
    from pypdf import PdfReader

    pdfs = _split_pdfs(split_dir)
    if not pdfs:
        return {"exists": False}
    try:
        lengths = [len(PdfReader(str(pdf)).pages) for pdf in pdfs]
    except Exception:  # noqa: BLE001 - an unreadable PDF means "cannot tell"
        return {"exists": True, "derived": False, "papers": len(pdfs), "reason": "a split PDF could not be read"}
    if sum(lengths) != page_count:
        return {
            "exists": True,
            "derived": False,
            "papers": len(pdfs),
            "reason": f"the split holds {sum(lengths)} pages and the scan has {page_count}, so which page is in which paper is not known",
        }
    starts, at = [], 1
    for length in lengths:
        starts.append(at)
        at += length
    return {"exists": True, "derived": True, "papers": len(pdfs), "starts": starts, "lengths": lengths}


def _expected_pages(request: Any, split_dir: Path) -> dict:
    """How many pages a paper should have, and where that comes from."""
    from opengrader.core.pipeline import split_page_count

    count, source = split_page_count(request)
    if count:
        return {"pages_per_paper": count, "source": {"given": "the page count the teacher set", "template": "the blank template's length"}[source]}
    try:
        from opengrader.core.pages.catalog import CATALOG_DIRNAME, load_catalog

        total = load_catalog(split_dir / CATALOG_DIRNAME).qr_total_pages
        if total:
            return {"pages_per_paper": total, "source": "the paper length printed in its QR codes"}
    except (OSError, ValueError, KeyError):
        pass
    if _split_pdfs(split_dir):
        try:
            from opengrader.core.pages.split_review import read_part, typical_submission

            parts = [read_part(split_dir, pdf.stem) for pdf in _split_pdfs(split_dir)]
            typical, _printed = typical_submission(parts)
            if typical:
                return {"pages_per_paper": typical, "source": "what most papers of the current split look like"}
        except Exception:  # noqa: BLE001 - a guess at the usual length is optional
            pass
    return {"pages_per_paper": None, "source": ""}


def _pending_findings(split_dir: Path) -> list[str]:
    from opengrader.core.pages.split_review import describe_split_pending, pending_split_findings

    try:
        return describe_split_pending(pending_split_findings(split_dir))
    except Exception:  # noqa: BLE001 - a review that cannot be read is not the assistant's concern
        return []


# -- prepare --------------------------------------------------------------------------


def _ink(image: Any) -> float:
    """Fraction of dark pixels on the page as rendered.

    Measured at full size: on a shrunken copy a pen stroke is averaged into
    light grey and every written page read as blank. On the cs101 sample
    scan (150 dpi) written pages measure 0.005 or more, a blank one 0.0002."""
    from opengrader.core.pdf_utils import SCANNED_INK_LEVEL, ink_fraction

    fraction = ink_fraction(image, level=SCANNED_INK_LEVEL)
    # A page that cannot be measured is not called blank.
    return 1.0 if fraction is None else fraction


def prepare(context: PrepareContext) -> Prepared:
    import fitz

    from opengrader.core.pdf_utils import render_page_to_image

    section = str(context.options.get("section") or "")
    progress = context.options.get("on_progress")
    request, scan = _scan_for(context.class_folder, section)
    _refuse_if_read(request)
    require_tesseract()  # no override: the pages show student work
    roster = _roster(context.class_folder)
    split_dir = request.split_dir
    sha = scan_digest(scan)

    with fitz.open(str(scan)) as doc:
        page_count = len(doc)
    if page_count < 2:
        raise AgentError("the scan has one page, so there is nothing to split")

    facts, reason = _catalog_facts(split_dir, page_count)
    current = _current_split(split_dir, page_count)
    teacher_notes: list[str] = []
    pages: list[dict] = []
    done = 0
    printed = _scan_print(context.class_folder, request, scan, page_count)
    not_hidden: list[dict] = []
    hidden_by: dict[str, int] = {}
    print_from: dict[int, str] = {}
    with fitz.open(str(scan)) as doc:
        for first in range(0, page_count, _BATCH):
            numbers = list(range(first + 1, min(first + _BATCH, page_count) + 1))
            items, inks = [], {}
            for number in numbers:
                image = render_page_to_image(doc, number - 1, dpi=PAGE_DPI, cache=False)[0].convert("RGB")
                inks[number] = _ink(image)
                # Writing first, then identities: both layers apply, and the
                # final re-read in page_redaction sees the page as it is sent.
                masked = printed.mask(number, image) if printed is not None else None
                if masked is not None and masked.image is not None:
                    image = masked.image
                    hidden_by[masked.reference] = hidden_by.get(masked.reference, 0) + 1
                    print_from[number] = _print_route(masked.reference, printed)
                else:
                    why = masked.reason if masked is not None else "the pages could not be lined up with each other"
                    not_hidden.append({"page": number, "reason": why})
                items.append((number, image, roster))
            results = redact_pages(items, max_side=PAGE_MAX_SIDE)
            for number in numbers:
                result = results[number]
                entry: dict[str, Any] = {"page": number}
                if result.image is None:
                    entry["withheld"] = True
                    entry["reason"] = result.withheld_reason
                    teacher_notes.append(f"Scan page {number} was withheld ({result.withheld_reason}).")
                else:
                    target = context.folder / PAGES_DIRNAME / _page_name(number)
                    result.image.save(target)
                    width, height = result.image.size
                    entry.update({"file": f"{PAGES_DIRNAME}/{target.name}", "width": width, "height": height})
                entry.update(facts.get(number, {}))
                entry["print_from"] = print_from.get(number, "")
                entry["writing_hidden"] = not any(item["page"] == number for item in not_hidden)
                entry["blank"] = inks[number] < _BLANK_INK
                if current.get("derived"):
                    entry["current_paper"] = max(i for i, start in enumerate(current["starts"], start=1) if start <= number)
                pages.append(entry)
            done += len(numbers)
            if callable(progress):
                progress(done, page_count)

    check = describe_check(len(roster))
    writing = _describe_writing(page_count, hidden_by, not_hidden)
    layout: dict[str, Any] = {
        "redaction": f"{writing} {check}",
        "writing_not_hidden": not_hidden,
        "page_count": page_count,
        "pages": pages,
        "withheld_pages": [p["page"] for p in pages if p.get("withheld")],
        "print_grouping": _grouping_name(printed),
        "page_facts_known": bool(facts),
        "expected": _expected_pages(request, split_dir),
        "why_help": _why(reason, current, _pending_findings(split_dir)),
        "current_split": _current_split_json(current),
        "facts_explained": (
            "printed_page: the page number Opengrader read on the page; matched_printed_page: false means the page "
            "matched no printed page (a blank, scratch paper or another document); qr_page: the page number in the "
            "page's own QR code; blank: almost no ink; current_paper: which paper the present split puts the page in; "
            "writing_hidden: false means the student's writing on this page could not be told from the print, so it "
            "is not greyed out (names and IDs are still painted black); print_from: how the print was told from the "
            "writing on this page: \"template\" (the class's blank template), \"copies (split catalog)\" (other copies "
            "of the page, grouped by the split's page matching), \"copies (matched here)\" (other copies, grouped "
            "again just for this folder because the split's matching could not be used), \"no print\" (nothing on "
            "the page is print, so all ink is greyed), or \"\" (not greyed out); print_grouping: where the grouping "
            "of copies came from for the whole scan (\"split catalog\", \"matched here\", or \"\" when templates "
            "covered every page)."
        ),
    }
    teacher_notes.extend(_grouping_notes(printed))
    if not facts:
        teacher_notes.append("Opengrader has not read this scan's page numbers yet, so the assistant sees the pictures only.")
    # Last line of defence: nothing from the roster may be in the task.
    _assert_no_student(json.dumps(layout, ensure_ascii=False), roster, "the layout task")
    teacher_notes.insert(0, check)
    teacher_notes.insert(0, writing)
    for item in not_hidden:
        teacher_notes.append(
            f"Scan page {item['page']}: the student's writing was not greyed out ({item['reason']}); "
            "only names, IDs, QR codes and long numbers were painted out."
        )
    starts = list(current["starts"]) if current.get("derived") else []
    return Prepared(
        layout=layout,
        marker={"pages": page_count},
        record={
            "scan": str(scan),
            "scan_name": scan.name,
            "scan_sha256": sha,
            "page_count": page_count,
            "section": request.section,
            "current_starts": starts,
            "teacher_notes": teacher_notes,
        },
        proposal={"starts": starts, "note": ""},
    )


def _scan_print(class_folder: Path, request: Any, scan: Path, page_count: int) -> ScanPrint | None:
    """What is printed on each scan page: from the class's blank template(s),
    else from the copies of each page (the split's page catalog when it was
    made, else matched here). None when that cannot be worked out at all;
    every page then gets `page_redaction` alone, and says so."""
    from opengrader.core.pages.catalog import CATALOG_DIRNAME

    try:
        templates = class_templates(class_folder, getattr(request, "blank_template", None), exclude=[scan])
        return ScanPrint.build(
            scan, page_count, dpi=PAGE_DPI, templates=templates, catalog_dir=request.split_dir / CATALOG_DIRNAME
        )
    except Exception:  # noqa: BLE001 - the pages still get page_redaction, and the notes say so
        return None


def _grouping_name(printed: ScanPrint | None) -> str:
    """Where this scan's copies were grouped, in the words layout.json uses."""
    return {"catalog": "split catalog", "matched here": "matched here"}.get(printed.source, "") if printed else ""


def _print_route(reference: str, printed: ScanPrint | None) -> str:
    """How one page's print was known (the `print_from` value in layout.json)."""
    if reference == "copies":
        return f"copies ({_grouping_name(printed) or 'matched here'})"
    return {"template": "template", "no-print": "no print"}.get(reference, "")


def _grouping_notes(printed: ScanPrint | None) -> list[str]:
    """Teacher-only lines on a fallback: when the split's page matching was not
    used, say so and why, so the cheaper route is never silent."""
    if printed is None:
        return ["The pages could not be lined up with a template or with each other, so no writing was greyed out."]
    if printed.source == "catalog":
        return ["The print on pages without a template was told apart using the split's own page matching."]
    if printed.source == "matched here":
        return [
            "The split's page matching was not used for these pages "
            f"({printed.catalog_refused or 'no reason recorded'}), so copies of each page were matched again here; "
            "printed pages that look alike (for example two versions of one assignment) can be mixed up that way."
        ]
    return []


def _describe_writing(page_count: int, hidden_by: Mapping[str, int], not_hidden: list[dict]) -> str:
    """One plain sentence on how the students' writing was hidden."""
    hidden = sum(hidden_by.values())
    if not hidden:
        return (
            "Students' writing could not be told from the print on any page (no blank template, and fewer than "
            f"{MIN_COPIES} copies of each page), so it is not greyed out."
        )
    sources = []
    if hidden_by.get("template"):
        sources.append("the blank template")
    if hidden_by.get("copies"):
        sources.append("the other copies of each page")
    told = f" (the print was told apart by {' and '.join(sources)})" if sources else ""
    where = "every page" if not not_hidden else f"{hidden} of {page_count} pages"
    return f"Students' writing is greyed out on {where}{told}; printed text is kept."


def _why(reason: str, current: Mapping[str, Any], findings: list[str]) -> list[str]:
    lines: list[str] = []
    if reason:
        lines.append(f"Opengrader could not tell where each paper starts: {reason}.")
    if findings:
        lines.append("The present split looks wrong in these places:")
        lines += [f"  {line}" for line in findings]
    if not lines:
        lines.append("The teacher asked for a second opinion on where each paper starts.")
    return lines


def _current_split_json(current: Mapping[str, Any]) -> dict:
    if not current.get("exists"):
        return {"exists": False, "note": "The scan has not been cut yet."}
    if not current.get("derived"):
        return {
            "exists": True,
            "papers": current.get("papers"),
            "note": f"The scan has been cut, but which pages are in which paper could not be worked out: {current.get('reason', '')}.",
        }
    return {
        "exists": True,
        "papers": current["papers"],
        "starts": current["starts"],
        "pages_per_paper": current["lengths"],
        "note": "Where the present split starts each paper; this is the starting proposal.",
    }


# -- check and validate ----------------------------------------------------------------


def _is_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def check_shape(layout: dict, proposal: dict) -> None:
    starts = proposal.get("starts")
    if not isinstance(starts, list):
        raise AgentError("proposal.json has no 'starts' list")
    count = int(layout["page_count"])
    for value in starts:
        if not _is_int(value):
            raise AgentError(f"every start must be a whole page number, not {value!r}")
        if not 1 <= value <= count:
            raise AgentError(f"page {value} is not in the scan, which has pages 1 to {count}")
    note = proposal.get("note", "")
    if not isinstance(note, str):
        raise AgentError("the note must be text")


def _page(layout: Mapping[str, Any], number: int) -> Mapping[str, Any]:
    return layout["pages"][number - 1]


def validate(layout: dict, proposal: dict) -> Validation:
    result = Validation()
    starts = list(proposal.get("starts", []))
    count = int(layout["page_count"])
    result.errors += validate_starts(starts, count)
    if result.errors:
        return result
    plan = SplitPlan("", "-", count, tuple(starts))
    ranges = paper_ranges(plan)
    lengths = [last - first + 1 for first, last in ranges]
    expected = layout.get("expected", {}).get("pages_per_paper")
    if not expected and len(lengths) > 2:
        expected = max(set(lengths), key=lambda length: (lengths.count(length), length))
        basis = "most papers have"
    else:
        basis = "papers should have"
    if expected:
        odd = [f"paper {n} (scan pages {a}-{b}) has {b - a + 1}" for n, (a, b) in enumerate(ranges, start=1) if b - a + 1 != expected]
        if odd:
            shown = "; ".join(odd[:6]) + (f"; and {len(odd) - 6} more" if len(odd) > 6 else "")
            result.warnings.append(
                f"{basis} {expected} pages, but {shown}. If that is right (an extra sheet, a missing page), say so in your summary."
            )
    printed_first = min(
        (p["printed_page"] for p in layout["pages"] if p.get("printed_page") is not None), default=None
    )
    for n, start in enumerate(starts, start=1):
        page = _page(layout, start)
        if page.get("withheld"):
            result.warnings.append(
                f"paper {n} starts on scan page {start}, which was withheld, so you cannot see it; the teacher must check that start."
            )
        elif page.get("printed_page") is not None and printed_first is not None and page["printed_page"] != printed_first:
            result.warnings.append(
                f"paper {n} starts on scan page {start}, which Opengrader read as page {page['printed_page']} of a paper, not its first page."
            )
        elif page.get("matched_printed_page") is False:
            result.warnings.append(
                f"paper {n} starts on scan page {start}, which matched no printed page (blank or scratch paper?). "
                "A paper usually starts on its first printed page."
            )
    chosen = set(starts)
    if printed_first is not None:
        for page in layout["pages"]:
            if page.get("printed_page") == printed_first and page["page"] not in chosen and page["page"] != 1:
                result.warnings.append(
                    f"scan page {page['page']} was read as page {printed_first} of a paper but no paper starts there."
                )
    return result


# -- the assistant's one write -----------------------------------------------------------


def set_starts(folder: Path, starts: list[int], note: str | None = None) -> Validation:
    """Replace the whole list of paper starts (1-based scan pages); keep the note unless one is given."""

    def change(layout: dict, proposal: dict) -> None:
        if not isinstance(starts, list) or not all(_is_int(value) for value in starts):
            raise AgentError("starts must be whole page numbers, like 1,7,13")
        proposal["starts"] = list(starts)
        if note is not None:
            proposal["note"] = str(note)[:_NOTE_LIMIT]

    return edit_proposal(folder, change)


# -- preview ---------------------------------------------------------------------------------


def preview(folder: Path, layout: dict, proposal: dict) -> list[Path]:
    """One contact sheet per proposed paper (`proposal-p<N>.png`), made from the
    page pictures already in `pages/`, so it shows nothing the assistant could not see."""
    from PIL import Image, ImageDraw

    pages_dir = folder / PAGES_DIRNAME
    for stale in pages_dir.glob("proposal-p*.png"):
        stale.unlink()
    starts = list(proposal.get("starts", []))
    errors = validate_starts(starts, int(layout["page_count"]))
    if errors:
        raise AgentError("fix these first: " + " ".join(errors))
    written: list[Path] = []
    plan = SplitPlan("", "-", int(layout["page_count"]), tuple(starts))
    for n, (first, last) in enumerate(paper_ranges(plan), start=1):
        tiles = []
        for number in range(first, last + 1):
            entry = _page(layout, number)
            source = pages_dir / _page_name(number)
            if entry.get("withheld") or not source.is_file():
                tile = Image.new("RGB", (int(_THUMB_HEIGHT * 0.78), _THUMB_HEIGHT), (200, 200, 200))
                ImageDraw.Draw(tile).text((10, _THUMB_HEIGHT // 2), "withheld", fill=(60, 60, 60))
            else:
                with Image.open(source) as opened:
                    tile = opened.convert("RGB")
                tile.thumbnail((_THUMB_HEIGHT * 2, _THUMB_HEIGHT))
                tile = tile.copy()
            ImageDraw.Draw(tile).text((6, 4), f"scan p.{number}", fill=(220, 30, 30))
            tiles.append(tile)
        rows = [tiles[i : i + _SHEET_COLUMNS] for i in range(0, len(tiles), _SHEET_COLUMNS)]
        width = max(sum(t.width + 6 for t in row) for row in rows) + 6
        height = sum(max(t.height for t in row) + 6 for row in rows) + 6
        sheet = Image.new("RGB", (width, height), (90, 90, 90))
        y = 6
        for row in rows:
            x = 6
            for tile in row:
                sheet.paste(tile, (x, y))
                x += tile.width + 6
            y += max(t.height for t in row) + 6
        target = pages_dir / f"proposal-p{n}.png"
        sheet.save(target)
        written.append(target)
    return written


# -- teacher: review and use ----------------------------------------------------------------


def _plan_of(context: ApplyContext) -> SplitPlan:
    record = context.record
    return SplitPlan(
        scan_name=str(record.get("scan_name", "")),
        scan_sha256=str(record.get("scan_sha256", "")),
        page_count=int(record.get("page_count", context.layout["page_count"])),
        starts=tuple(context.proposal.get("starts", [])),
        by="assistant",
        note=str(context.proposal.get("note", "")),
    )


def describe(context: ApplyContext) -> list[str]:
    starts = list(context.proposal.get("starts", []))
    if not starts:
        return ["The assistant has not marked where the papers start yet."]
    plan = _plan_of(context)
    errors = validate_starts(starts, plan.page_count)
    if errors:
        return ["The marks are not usable yet:", *[f"  {line}" for line in errors]]
    lines = [f"The assistant marked {len(starts)} paper(s) in the {plan.page_count}-page scan:", *[f"  {line}" for line in describe_plan(plan)]]
    before = list(context.record.get("current_starts") or [])
    if before:
        lines.append(f"The present split has {len(before)} paper(s); the assistant's has {len(starts)}.")
        added, dropped = sorted(set(starts) - set(before)), sorted(set(before) - set(starts))
        if not added and not dropped:
            lines.append("The starts are the same as the present split, so nothing would change.")
        else:
            if added:
                lines.append("New starts on scan page(s): " + ", ".join(map(str, added)) + ".")
            if dropped:
                lines.append("No longer starts: scan page(s) " + ", ".join(map(str, dropped)) + ".")
    elif context.layout.get("current_split", {}).get("exists"):
        lines.append("The scan was already cut, but how could not be compared page by page; the next run cuts it again by these marks.")
    if plan.note:
        lines.append(f"The assistant's note: {plan.note}")
    return lines


def apply(context: ApplyContext) -> ApplyResult:
    from opengrader.core.pipeline import section_requests, split_input_pdf
    from opengrader.core.pipeline_settings import request_for_class_folder

    plan = _plan_of(context)
    if not plan.starts:
        raise AgentError("the assistant has not marked where the papers start yet")
    section = str(context.record.get("section", ""))
    scan = Path(str(context.record.get("scan", "")))
    try:
        request = request_for_class_folder(context.class_folder)
        if section:
            request = next((item for item in section_requests(request) if item.section == section), None)
            if request is None:
                raise AgentError(f"section {section!r} is not in this class any more; make the folder again")
    except (ValueError, OSError) as exc:
        raise AgentError(str(exc)) from exc
    # The pages the assistant saw must be the pages that get cut.
    current = split_input_pdf(request)
    if current is None or current.resolve() != scan.resolve() or not scan.is_file() or scan_digest(scan) != plan.scan_sha256:
        raise AgentError(
            "the scan is not the file this folder was made from (it was replaced or scanned again), so these marks "
            "would cut the wrong pages. Make the folder again."
        )
    _refuse_if_read(request)
    try:
        write_split_plan(request.output_dir, plan, section=section)
    except ValueError as exc:
        raise AgentError(str(exc)) from exc
    message = (
        f"Saved. The next run cuts the scan where your assistant marked ({len(plan.starts)} papers); "
        "the split is checked again after."
    )
    if _split_pdfs(request.split_dir):
        message += " The scan was already cut, so the next run cuts it again by these marks."
    return ApplyResult(message, {"starts": list(plan.starts)})


# -- the assistant's command ----------------------------------------------------------------


def _parse_starts(text: str) -> list[int]:
    try:
        return [int(piece) for piece in text.replace(" ", "").split(",") if piece]
    except ValueError:
        raise AgentError(f"starts must be whole page numbers separated by commas, like 1,7,13 (not {text!r})") from None


def _split_command() -> "click.Command":
    import click

    from opengrader.cli import CONTEXT_SETTINGS

    @click.command("split", context_settings=CONTEXT_SETTINGS)
    @click.option("--starts", required=True, help="The scan pages where each paper starts, e.g. 1,7,13,19 (replaces the whole list).")
    @click.option("--note", default=None, help="A sentence for the teacher: what you were unsure of.")
    def split(starts: str, note: str | None) -> None:
        """Say where each paper starts in the scan."""
        try:
            result = set_starts(find_packet_root(kind=KIND_LAYOUT), _parse_starts(starts), note)
        except AgentError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            sys.exit(2)
        print("Saved.")
        for line in result.errors:
            print(f"  error: {line}")
        for line in result.warnings:
            print(f"  warning: {line}")

    return split


def _mcp_split(folder: Path, args: Mapping[str, Any]) -> dict:
    starts = args.get("starts")
    if not isinstance(starts, list):
        raise AgentError("starts must be a list of page numbers")
    note = args.get("note")
    result = set_starts(folder, starts, None if note is None else str(note))
    return {"saved": True, **result.to_json()}


_MCP_TOOL = {
    "name": "layout_split",
    "description": (
        "Say where each student's paper starts in the scan: starts is the list of scan page numbers "
        "(1-based), the first being 1, e.g. [1, 7, 13, 19]. It replaces your whole earlier list. "
        "note is one sentence for the teacher about what you were unsure of. Opengrader checks it "
        "now and tells you what is still wrong."
    ),
    "inputSchema": {
        "type": "object",
        "properties": {
            "starts": {"type": "array", "items": {"type": "integer"}, "description": "Scan pages where papers start, e.g. [1, 7, 13]."},
            "note": {"type": "string"},
        },
        "required": ["starts"],
        "additionalProperties": False,
    },
}

PURPOSE_SPEC = Purpose(
    name=PURPOSE,
    title="where each paper starts in the scan",
    guide="agent-layout-split.md",
    prepare=prepare,
    check_shape=check_shape,
    validate=validate,
    describe=describe,
    apply=apply,
    preview=preview,
    cli_command=_split_command,
    mcp_tool=_MCP_TOOL,
    mcp_call=_mcp_split,
)
register_purpose(PURPOSE_SPEC)
