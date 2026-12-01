"""Layout job 1, `regions`: an assistant draws the answer boxes on a blank assignment.

An assignment Opengrader did not print has no labels of its own to read, so
the pipeline needs a region map (`core/region_map.py`): one box per question,
saved next to the blank template as `<template>.regions.json`. Opengrader
drafts the boxes itself (`propose_region_map`); this job lets the teacher's
AI assistant *look at* the blank pages and correct the draft.

The folder holds only the blank template's pages as pictures (no student has
written on them), Opengrader's draft drawn on copies, and the answer key's
question list. The assistant's boxes go through `set_region`, which refuses a
malformed one; `use` (teacher) turns the proposal into a `RegionMap`, checks
it with `validate_region_map`, saves it, and tells the class's pipeline
settings to read by it.

Boxes the assistant writes are `x0,y0,x1,y1` (corners, 0 to 1, top-left
origin). `core/region_map.py` stores `x,y,width,height`; `_to_bbox` and
`_to_corners` are the only places the two meet.
"""

from __future__ import annotations

import hashlib
import math
import re
import sys
from collections.abc import Mapping
from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING, Any

from opengrader.core.region_map import (
    SEVERITY_ERROR,
    MappedQuestion,
    RegionBox,
    RegionMap,
    RegionMapError,
    RegionMapProposal,
    _pdf_identity,
    blank_region_map,
    default_region_map_path,
    propose_region_map,
    region_map_errors,
    region_map_from_json,
    region_map_to_json,
    render_region_map_page,
    save_region_map,
    seed_region_map_from_qa,
    validate_region_map,
)

from .answer_key import _assert_no_student, _identities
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

if TYPE_CHECKING:  # pragma: no cover
    import click

__all__ = ["PURPOSE", "TEMPLATE_DPI", "build_region_map", "find_template", "is_opengrader_template", "set_region"]

PURPOSE = "regions"
# Big enough to read a printed question and see where the blank space is,
# small enough that a page costs an assistant little.
TEMPLATE_DPI = 130
_TOLERANCE = 0.002
_MIN_SIDE = 0.01
# What the assistant cannot fix, so `check` leaves them to the teacher.
_TEACHER_ONLY_KINDS = frozenset({"missing_name_field", "missing_id_field"})
# The label Opengrader prints before each question: "3.  (10 pts)".
_OPENGRADER_LABEL = re.compile(r"^\s*\d+[A-Za-z]?\.\s+\(\s*\d+(?:\.\d+)?\s*pts?\s*\)", re.MULTILINE)


# -- the template ---------------------------------------------------------------


def is_opengrader_template(pdf: Path) -> bool:
    """True for a PDF Opengrader printed: its "3.  (10 pts)" labels already say
    where every answer goes, so a region map would only get in their way."""
    import fitz

    with fitz.open(str(pdf)) as doc:
        return any(_OPENGRADER_LABEL.search(page.get_text("text")) for page in doc)


def find_template(class_folder: Path, explicit: str | Path | None = None) -> Path:
    """The blank assignment the pipeline reads this class by."""
    from opengrader.core.class_folder import scan_class_folder
    from opengrader.core.pipeline_settings import load_folder_settings

    found = scan_class_folder(class_folder)
    if explicit:
        template = Path(explicit).expanduser().resolve()
    else:
        saved = load_folder_settings(class_folder)
        candidates = [Path(saved.blank_template)] if saved and saved.blank_template else []
        if found.blank_template is not None:
            candidates.append(found.blank_template)
        template = next((c.resolve() for c in candidates if c.is_file()), None)  # type: ignore[assignment]
        if template is None:
            raise AgentError(
                "no blank assignment PDF found in the class folder (a PDF with 'blank' or "
                "'template' in its name). Give it with --template."
            )
    if not template.is_file() or template.suffix.lower() != ".pdf":
        raise AgentError(f"{template} is not a PDF file")
    scan = found.scan.resolve() if found.scan is not None and found.scan.is_file() else None
    if scan is not None and scan == template:
        raise AgentError(
            f"{template.name} is the scan of student work, not a blank assignment. "
            "Give the blank copy with --template."
        )
    return template


# -- coordinates ----------------------------------------------------------------


def _to_bbox(box: list[float]) -> tuple[float, float, float, float]:
    x0, y0, x1, y1 = box
    return (round(x0, 4), round(y0, 4), round(x1 - x0, 4), round(y1 - y0, 4))


def _to_corners(bbox: tuple[float, float, float, float]) -> list[float]:
    x, y, w, h = bbox
    return [round(x, 4), round(y, 4), round(x + w, 4), round(y + h, 4)]


def _clean_box(raw: Any, where: str) -> list[float]:
    try:
        values = [float(v) for v in raw]
    except (TypeError, ValueError):
        raise AgentError(f"{where}: a box is four numbers x0,y0,x1,y1") from None
    if len(values) != 4 or not all(math.isfinite(v) for v in values):
        raise AgentError(f"{where}: a box is four numbers x0,y0,x1,y1")
    x0, y0, x1, y1 = values
    if min(values) < -_TOLERANCE or max(values) > 1 + _TOLERANCE:
        raise AgentError(
            f"{where}: the box {x0:g},{y0:g},{x1:g},{y1:g} is off the page; every number is "
            "a fraction between 0 and 1"
        )
    if x1 - x0 < _MIN_SIDE or y1 - y0 < _MIN_SIDE:
        raise AgentError(
            f"{where}: the box {x0:g},{y0:g},{x1:g},{y1:g} is empty or upside down; "
            "x0,y0 is the top-left corner and x1,y1 the bottom-right"
        )
    return [min(1.0, max(0.0, round(v, 4))) for v in values]


# -- layout.json <-> RegionMap --------------------------------------------------


def _question_ids(layout: Mapping[str, Any]) -> list[str]:
    return [str(q["id"]) for q in layout.get("questions", [])]


def check_shape(layout: dict, proposal: dict) -> None:
    pages = int(layout.get("source_pages", 0))
    questions = proposal.get("questions")
    if not isinstance(questions, dict):
        raise AgentError("proposal.json has no 'questions' object")
    known = set(_question_ids(layout))
    for qid, entry in questions.items():
        if qid not in known:
            raise AgentError(f"unknown question {qid!r}; the questions are: {', '.join(sorted(known)) or 'none'}")
        boxes = entry.get("boxes") if isinstance(entry, dict) else None
        if not isinstance(boxes, list):
            raise AgentError(f"{qid}: 'boxes' must be a list")
        seen: set[int] = set()
        for item in boxes:
            if not isinstance(item, dict):
                raise AgentError(f"{qid}: each box is an object with 'page' and 'box'")
            page = item.get("page")
            if not isinstance(page, int) or isinstance(page, bool) or not 1 <= page <= pages:
                raise AgentError(f"{qid}: page {page!r} is not one of this assignment's pages (1 to {pages})")
            if page in seen:
                raise AgentError(f"{qid} has two boxes on page {page}")
            seen.add(page)
            _clean_box(item.get("box"), f"{qid} on page {page}")


def build_region_map(
    layout: Mapping[str, Any],
    proposal: Mapping[str, Any],
    *,
    identity: tuple[str, str, int, tuple[float, float]] | None = None,
    base: RegionMap | None = None,
) -> RegionMap:
    """The proposal as a `RegionMap`. Questions with no box are left out.

    `identity` is the template's (name, sha, pages, size); without it the
    numbers `layout.json` carries stand in (enough to check or draw a
    preview). `base` supplies the name/ID/title boxes Opengrader drafted.
    """
    if identity is None:
        identity = ("template.pdf", "", int(layout["source_pages"]), tuple(layout["source_page_size"]))  # type: ignore[assignment]
    name, digest, pages, size = identity
    entries = proposal.get("questions", {})
    questions: list[MappedQuestion] = []
    for number, info in enumerate(layout.get("questions", []), start=1):
        boxes = [
            RegionBox(int(item["page"]), _to_bbox(_clean_box(item["box"], str(info["id"]))))
            for item in sorted(entries.get(info["id"], {}).get("boxes", []), key=lambda b: (b["page"], b["box"][1]))
        ]
        if not boxes:
            continue
        draft = (info.get("draft") or {}).get("boxes") or []
        unchanged = len(draft) == len(boxes) and all(
            d["page"] == b.page and _to_bbox(d["box"]) == b.bbox for d, b in zip(draft, boxes)
        )
        questions.append(
            MappedQuestion(
                question_id=str(info["id"]),
                number=number,
                page=boxes[0].page,
                bbox=boxes[0].bbox,
                possible_points=info.get("points"),
                question_type=info.get("type") or "free_response",
                continuations=tuple(boxes[1:]),
                prompt=str(info.get("prompt", "")),
                confidence=(info.get("draft") or {}).get("confidence") if unchanged else None,
            )
        )
    start = base or RegionMap(source_name=name, source_sha256=digest, source_pages=pages, source_page_size=tuple(size))  # type: ignore[arg-type]
    return replace(
        start,
        source_name=name,
        source_sha256=digest,
        source_pages=pages,
        source_page_size=tuple(size),  # type: ignore[arg-type]
        questions=tuple(questions),
    )


def validate(layout: dict, proposal: dict) -> Validation:
    result = Validation()
    region_map = build_region_map(layout, proposal)
    for finding in validate_region_map(region_map, page_count=int(layout["source_pages"])):
        if finding.severity == SEVERITY_ERROR:
            result.errors.append(finding.message)
        elif finding.kind in _TEACHER_ONLY_KINDS:
            # The proposal carries questions only; the field boxes come from
            # the draft at `use`. A folder made before `drafted_fields`
            # existed has no entry and keeps the note.
            drafted = layout.get("drafted_fields") or {}
            field = "name" if finding.kind == "missing_name_field" else "student_id"
            if not drafted.get(field):
                result.notes.append(finding.message)
        else:
            result.warnings.append(finding.message)
    mapped = {q.question_id for q in region_map.questions}
    for qid in _question_ids(layout):
        if qid not in mapped:
            result.warnings.append(
                f"{qid} has no box, so its answers would not be cut out. Add one, or tell the "
                "teacher you could not find where it is answered."
            )
    return result


# -- the assistant's one write ------------------------------------------------


def set_region(
    folder: Path,
    question: str,
    box: list[float] | None = None,
    *,
    page: int | None = None,
    add: bool = False,
    clear: bool = False,
) -> Validation:
    """Set, add or clear the box(es) of one question.

    Without `add` the box on `page` is replaced (the question's first page by
    default), so fixing a box never loses a continuation on another page.
    With `add` it is one more box, for an answer that runs onto another page.
    """

    def change(layout: dict, proposal: dict) -> None:
        if question not in _question_ids(layout):
            raise AgentError(f"unknown question {question!r}; the questions are: {', '.join(_question_ids(layout))}")
        entry = proposal.setdefault("questions", {}).setdefault(question, {"boxes": []})
        boxes: list[dict] = entry.setdefault("boxes", [])
        if clear:
            entry["boxes"] = []
            return
        if box is None:
            raise AgentError("give --box x0,y0,x1,y1 (or --clear)")
        pages = int(layout["source_pages"])
        target = page if page is not None else (boxes[0]["page"] if boxes else 1)
        if not 1 <= target <= pages:
            raise AgentError(f"page {target} is not one of this assignment's pages (1 to {pages})")
        cleaned = _clean_box(box, f"{question} on page {target}")
        existing = next((b for b in boxes if b["page"] == target), None)
        if add:
            if existing is not None:
                raise AgentError(f"{question} already has a box on page {target}; leave out --add to replace it")
            if not boxes:
                raise AgentError(f"{question} has no box yet; leave out --add to give it its first one")
            boxes.append({"page": target, "box": cleaned})
        elif existing is not None:
            existing["box"] = cleaned
        elif boxes:
            raise AgentError(
                f"{question} has boxes on page {', '.join(str(b['page']) for b in boxes)} but none on page "
                f"{target}; use --add for a continuation there, or --clear first to start over"
            )
        else:
            boxes.append({"page": target, "box": cleaned})
        boxes.sort(key=lambda b: (b["page"], b["box"][1]))

    return edit_proposal(folder, change)


# -- prepare --------------------------------------------------------------------


def _key_questions(qa_path: Path) -> list[str]:
    from opengrader.core.qa_file import load_qa_markdown

    document = load_qa_markdown(qa_path)
    ids: list[str] = []
    versions = [document.questions] + [document.version_questions.get(v, []) for v in document.versions]
    for questions in versions:
        for question in questions:
            for item in question.subquestions or [question]:
                if item.id not in ids:
                    ids.append(item.id)
    return ids


def _as_boxes(question: MappedQuestion) -> list[dict]:
    return [{"page": s.page, "box": _to_corners(s.bbox)} for s in question.segments]


def _universe(draft: RegionMap, key_ids: list[str], qa_path: Path | None) -> tuple[list[dict], RegionMap]:
    """The questions to box, each with the draft's guess. The key's ids when
    there is a key (a draft id the key does not know is matched by position,
    as `seed_region_map_from_qa` does); the draft's own otherwise."""
    drafted = list(draft.questions)
    if not key_ids:
        return (
            [
                {
                    "id": q.question_id,
                    "number": i,
                    "points": q.possible_points,
                    "type": q.question_type,
                    "prompt": q.prompt,
                    "draft": {"boxes": _as_boxes(q), "confidence": q.confidence},
                }
                for i, q in enumerate(drafted, start=1)
            ],
            draft,
        )
    from opengrader.core.qa_file import load_qa_markdown

    placeholder = replace(
        draft,
        questions=tuple(MappedQuestion(qid, i, 1, (0.0, 0.0, 1.0, 1.0)) for i, qid in enumerate(key_ids, start=1)),
    )
    info = {q.question_id: q for q in seed_region_map_from_qa(placeholder, load_qa_markdown(qa_path)).questions}  # type: ignore[arg-type]
    by_id = {q.question_id: q for q in drafted}
    questions, matched = [], []
    for index, qid in enumerate(key_ids):
        guess = by_id.get(qid)
        if guess is None and index < len(drafted) and drafted[index].question_id not in key_ids:
            guess = drafted[index]
        entry = info[qid]
        questions.append(
            {
                "id": qid,
                "number": index + 1,
                "points": entry.possible_points,
                "type": entry.question_type,
                "prompt": entry.prompt,
                "draft": {"boxes": _as_boxes(guess), "confidence": guess.confidence} if guess else None,
            }
        )
        if guess is not None:
            matched.append(replace(guess, question_id=qid, number=index + 1))
    return questions, replace(draft, questions=tuple(matched))


def prepare(context: PrepareContext) -> Prepared:
    from opengrader.core.class_folder import scan_class_folder
    from opengrader.core.pdf_utils import render_page_to_image

    import fitz

    template = find_template(context.class_folder, context.options.get("template"))
    if not context.options.get("force") and is_opengrader_template(template):
        raise AgentError(
            f"{template.name} was made by Opengrader, so its printed question labels already say "
            "exactly where each answer goes. Boxes drawn by hand would only get in the way. "
            "(Use --force to make the folder anyway.)"
        )
    scanned = scan_class_folder(context.class_folder)
    qa_path = scanned.qa_file
    key_ids: list[str] = []
    if qa_path is not None:
        try:
            key_ids = _key_questions(qa_path)
        except Exception as exc:  # noqa: BLE001 - a broken key is told, not fatal here
            raise AgentError(f"the answer key {qa_path.name} could not be read ({exc}); fix it or move it away first") from exc

    review_reasons: list[str] = []
    try:
        proposal: RegionMapProposal = propose_region_map(template)
        draft, review_reasons = proposal.region_map, list(proposal.review_reasons)
    except Exception as exc:  # noqa: BLE001 - no OCR, odd PDF: the assistant still has the pages
        draft = blank_region_map(template)
        review_reasons = [f"Opengrader could not draft any boxes ({exc}); every box is for you to draw."]
    questions, draft = _universe(draft, key_ids, qa_path)

    identities = _identities(scanned.submissions)
    layout_text = " ".join(f"{q['id']} {q['prompt']}" for q in questions)
    _assert_no_student(layout_text, identities, "the answer key's text")

    name, digest, pages, size = _pdf_identity(template)
    layout: dict[str, Any] = {
        "source_pages": pages,
        "source_page_size": list(size),
        "key_present": qa_path is not None,
        "questions": questions,
        "review_reasons": review_reasons,
        # Whether Opengrader's draft found the Name / Student ID boxes. `use`
        # keeps those boxes from the draft (they are not the assistant's to
        # move), so `validate` must not tell the teacher they are missing.
        "drafted_fields": {
            "name": draft.name_field is not None,
            "student_id": draft.student_id_field is not None,
        },
        "pages": [],
    }
    draft_map = build_region_map(layout, {"questions": {q["id"]: {"boxes": (q["draft"] or {}).get("boxes", [])} for q in questions}}, base=draft)
    drawn: list[dict] = []
    with fitz.open(str(template)) as doc:
        for index in range(pages):
            image, width, height = render_page_to_image(doc, index, dpi=TEMPLATE_DPI, cache=False)
            image = image.convert("RGB")
            target = context.folder / PAGES_DIRNAME / f"template-p{index + 1}.png"
            image.save(target)
            layout["pages"].append(
                {"file": f"{PAGES_DIRNAME}/{target.name}", "page": index + 1, "kind": "template", "width": width, "height": height}
            )
            marked = render_region_map_page(template, draft_map, index + 1, base=(image.copy(), width, height))
            target = context.folder / PAGES_DIRNAME / f"draft-p{index + 1}.png"
            marked.save(target)
            drawn.append(
                {"file": f"{PAGES_DIRNAME}/{target.name}", "page": index + 1, "kind": "draft", "width": width, "height": height}
            )
    layout["pages"].extend(drawn)

    return Prepared(
        layout=layout,
        marker={"source_pages": pages},
        record={
            "template": str(template),
            "template_sha256": digest,
            "qa_file": str(qa_path) if qa_path else "",
            "draft_map": region_map_to_json(draft_map),
            "written_path": "",
            "written_sha256": "",
        },
        proposal={"questions": {q["id"]: {"boxes": (q["draft"] or {}).get("boxes", [])} for q in questions}},
    )


# -- preview --------------------------------------------------------------------


def preview(folder: Path, layout: dict, proposal: dict) -> list[Path]:
    from PIL import Image

    region_map = build_region_map(layout, proposal)
    written: list[Path] = []
    for page in range(1, int(layout["source_pages"]) + 1):
        source = folder / PAGES_DIRNAME / f"template-p{page}.png"
        if not source.is_file():
            raise AgentError(f"{source.name} is missing from pages/")
        with Image.open(source) as opened:
            image = opened.convert("RGB")
        width, height = image.size
        marked = render_region_map_page("", region_map, page, base=(image, width, height))
        target = folder / PAGES_DIRNAME / f"proposal-p{page}.png"
        marked.save(target)
        written.append(target)
    return written


# -- teacher: review and use --------------------------------------------------


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _final_map(context: ApplyContext) -> tuple[RegionMap, Path]:
    template = Path(str(context.record.get("template", "")))
    try:
        identity = _pdf_identity(template)
    except RegionMapError as exc:
        raise AgentError(str(exc)) from exc
    if identity[1] != context.record.get("template_sha256"):
        raise AgentError(
            f"{template.name} changed since this folder was made, so boxes drawn on the old pages "
            "would not fit it. Make the folder again."
        )
    base = region_map_from_json(context.record["draft_map"]) if context.record.get("draft_map") else None
    return build_region_map(context.layout, context.proposal, identity=identity, base=base), template


def describe(context: ApplyContext) -> list[str]:
    layout, proposal = context.layout, context.proposal
    region_map = build_region_map(layout, proposal)
    lines = [f"Answer boxes for {len(region_map.questions)} of {len(_question_ids(layout))} question(s):"]
    changed: list[str] = []
    for info in layout["questions"]:
        boxes = proposal["questions"].get(info["id"], {}).get("boxes", [])
        draft = (info.get("draft") or {}).get("boxes") or []
        where = ", ".join(f"page {b['page']}" for b in boxes) or "no box"
        lines.append(f"  {info['id']}: {where}")
        if [(b["page"], b["box"]) for b in boxes] != [(d["page"], d["box"]) for d in draft]:
            changed.append(info["id"])
    lines.append(
        "Different from Opengrader's own draft: " + (", ".join(changed) if changed else "nothing (the assistant kept the draft)")
    )
    template = Path(str(context.record.get("template", "")))
    target = default_region_map_path(template)
    if target.exists():
        mine = context.record.get("written_sha256") and _digest(target) == context.record["written_sha256"]
        if mine:
            lines.append(f"{target.name} is the file this folder wrote earlier and nobody changed it: it will be updated.")
        elif context.replace:
            lines.append(f"{target.name} already exists and will be replaced.")
        else:
            lines.append(f"{target.name} already exists and is not from this folder: use --replace to overwrite it.")
    else:
        lines.append(f"It will be saved as {target.name}, next to the blank assignment.")
    lines.append("The class's settings will then read answers by these boxes instead of aligning to the blank template.")
    return lines


def apply(context: ApplyContext) -> ApplyResult:
    from opengrader.core.pipeline_settings import (
        FolderPipelineSettings,
        load_folder_settings,
        load_split_choice,
        save_folder_settings,
    )

    region_map, template = _final_map(context)
    errors = region_map_errors(validate_region_map(region_map))
    if errors:
        raise AgentError("the boxes are not usable:\n" + "\n".join(f"  - {e.message}" for e in errors))
    target = default_region_map_path(template)
    if target.exists() and not context.replace:
        mine = context.record.get("written_sha256") and _digest(target) == context.record["written_sha256"]
        if not mine:
            raise AgentError(
                f"{target.name} already exists and is not the file this folder wrote (or it changed since). "
                "Replace it on purpose with --replace."
            )
    save_region_map(region_map, target)

    # The pipeline card refuses a blank template and a region map together
    # (`PipelineRequest.__post_init__`), and it unticks one when the other is
    # chosen. So the saved settings choose the region map and untick the
    # template; the template's path stays saved in case the teacher switches back.
    saved = load_folder_settings(context.class_folder) or FolderPipelineSettings(
        fixed_split=load_split_choice(context.class_folder) is True
    )
    try:
        save_folder_settings(
            context.class_folder, replace(saved, use_region_map=True, region_map=str(target), use_template=False)
        )
    except OSError as exc:
        raise AgentError(f"saved {target.name}, but could not update the class's settings: {exc}") from exc
    return ApplyResult(
        message=(
            f"Saved the answer boxes as {target.name} and set this class to read answers by them. "
            "The next run from the app (Prepare an assignment) uses these boxes instead of aligning "
            "to the blank template; scans already read keep their old crops until you run again."
        ),
        record_update={"written_path": str(target), "written_sha256": _digest(target)},
    )


# -- the assistant's command ----------------------------------------------------


def _region_command() -> "click.Command":
    import click

    from opengrader.cli import CONTEXT_SETTINGS

    @click.command("region", context_settings=CONTEXT_SETTINGS)
    @click.option("--question", required=True, help="The question id, e.g. q3.")
    @click.option("--box", "raw_box", default="", help="x0,y0,x1,y1 as fractions of the page (top-left origin).")
    @click.option("--page", type=int, default=None, help="The page the box is on (default: the question's first page).")
    @click.option("--add", is_flag=True, help="One more box, for an answer that continues on another page.")
    @click.option("--clear", is_flag=True, help="Remove this question's box(es).")
    def region(question: str, raw_box: str, page: int | None, add: bool, clear: bool) -> None:
        """Set, add or clear the answer box of one question."""
        try:
            folder = find_packet_root(kind=KIND_LAYOUT)
            box = None
            if raw_box:
                try:
                    box = [float(part) for part in raw_box.split(",")]
                except ValueError:
                    raise AgentError("--box is four numbers: x0,y0,x1,y1") from None
            result = set_region(folder, question, box, page=page, add=add, clear=clear)
        except AgentError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            sys.exit(2)
        print(f"{question}: saved.")
        for line in result.errors:
            print(f"  error: {line}")
        for line in result.warnings:
            print(f"  warning: {line}")

    return region


def _mcp_region(folder: Path, args: Mapping[str, Any]) -> dict:
    result = set_region(
        folder,
        str(args["question"]),
        [float(v) for v in args["box"]] if args.get("box") is not None else None,
        page=int(args["page"]) if args.get("page") is not None else None,
        add=bool(args.get("add")),
        clear=bool(args.get("clear")),
    )
    return {"saved": True, **result.to_json()}


_MCP_TOOL = {
    "name": "layout_region",
    "description": (
        "Set one question's answer box on the blank assignment. box is [x0,y0,x1,y1] as fractions "
        "(0 to 1) of the page picture, top-left origin: it should cover the whole space where a "
        "student writes that answer. page defaults to the question's first page; add=true adds a "
        "box on another page for an answer that continues; clear=true removes the question's boxes. "
        "Opengrader checks the box now and tells you what is still wrong."
    ),
    "inputSchema": {
        "type": "object",
        "properties": {
            "question": {"type": "string", "description": "A question id from layout_show, e.g. q3."},
            "box": {"type": "array", "items": {"type": "number", "minimum": 0, "maximum": 1}, "minItems": 4, "maxItems": 4},
            "page": {"type": "integer", "minimum": 1},
            "add": {"type": "boolean"},
            "clear": {"type": "boolean"},
        },
        "required": ["question"],
        "additionalProperties": False,
    },
}

PURPOSE_SPEC = Purpose(
    name=PURPOSE,
    title="answer boxes",
    guide="agent-layout-regions.md",
    prepare=prepare,
    check_shape=check_shape,
    validate=validate,
    describe=describe,
    apply=apply,
    preview=preview,
    cli_command=_region_command,
    mcp_tool=_MCP_TOOL,
    mcp_call=_mcp_region,
)
register_purpose(PURPOSE_SPEC)
