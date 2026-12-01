"""Layout job 3, `cuts`: an assistant finds where answers are on papers cut by guessing.

When a student wrote on plain paper, Opengrader finds each answer from the
question numbers written beside it (`core/pages/freeform.py`). Where a number
could not be read, the answer is *guessed*: `regions.json` says `found:
false` and the crop shows every page it might be on. A teacher fixes those by
hand (`answer-cuts set`, or a box drawn in the browser). This job lets the
teacher's AI assistant *look at* those papers and propose the places.

Student work is on these pages, so the folder is built with care:

* only the papers that have a guessed answer are included, each under an
  alias (`P01`, `P02`, ... in random order, never a name or file name);
* the assistant never needs to read what was written, only where: every
  patch of writing on a page is painted as a grey block (`writing_mask`),
  except the small marks in the left margin where students write their
  question numbers, and except a blank template's print when the page
  matches one;
* then every page goes through `page_redaction.redact_pages` (names, IDs,
  QR codes painted out, or the page withheld) before it is written;
* `layout.json` carries the questions from the answer key and the current
  cuts, never anything read from the paper (no reading, no name, no ID);
* which paper an alias is, and the time each `.submission.md` was last
  saved, live only in the class folder's record, so `use` can tell a paper
  somebody edited since.

The assistant writes one place at a time (`set_cut`); `use` (teacher) cuts
each answer through `regions.set_question_cut(..., by="assistant")`, the code
a hand fix uses. It never replaces a cut the teacher placed by hand, and
never writes over a paper saved since the folder was made.
"""

from __future__ import annotations

import json
import random
import sys
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

from opengrader.core.pages.regions import RegionError, parse_pages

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
from .layout_regions import _clean_box
from .page_redaction import class_identities, describe_check, redact_pages, require_tesseract
from .writing_mask import TemplatePrint, class_templates, mask_freeform_page

if TYPE_CHECKING:  # pragma: no cover
    import click

__all__ = ["PURPOSE", "PAGE_DPI", "PAGE_MAX_SIDE", "guessed_papers", "set_cut"]

PURPOSE = "cuts"
# Enough to see where a handwritten answer starts, small enough for an assistant.
PAGE_DPI = 150
PAGE_MAX_SIDE = 1600
# Cuts that share less than this much of a page (as a fraction) are not "overlapping".
_OVERLAP = 0.02
_SUBMISSION_SUFFIX = ".submission.md"


# -- which papers --------------------------------------------------------------


@dataclass(frozen=True)
class _Paper:
    path: Path
    identity: tuple[str, str]
    pdf: Path
    questions: tuple[Any, ...]  # regions.QuestionCut, in the paper's order
    to_place: tuple[str, ...]  # question ids whose place is a guess or missing


def _stem(path: Path) -> str:
    return path.name[: -len(_SUBMISSION_SUFFIX)] if path.name.endswith(_SUBMISSION_SUFFIX) else path.stem


def guessed_papers(class_folder: Path, *, paper: str = "", question: str = "") -> list[_Paper]:
    """The class's papers with an answer whose place was guessed (or has no
    crop at all), narrowed to one paper and/or one question when asked."""
    from opengrader.core.anonymize import discover_submission_paths
    from opengrader.core.class_folder import scan_class_folder
    from opengrader.core.pages.regions import _source_pdf, question_cuts
    from opengrader.core.submissions.student_file import load_student_submission_markdown

    scanned = scan_class_folder(class_folder)
    if scanned.submissions is None:
        raise AgentError("this class folder has no submissions yet; run Opengrader on the scan first")
    found: list[_Paper] = []
    for path in discover_submission_paths(scanned.submissions):
        if paper and paper.casefold() not in (_stem(path).casefold(), path.parent.name.casefold()):
            continue
        try:
            document = load_student_submission_markdown(path)
            cuts = question_cuts(path)
        except (OSError, ValueError):
            continue
        by_id = {q.question_id: q for q in document.questions}
        to_place = tuple(
            cut.question_id
            for cut in cuts
            # A crop-less question has no segments and was never recorded as found.
            if (not cut.found or (not cut.segments and not by_id[cut.question_id].response_image_path))
            and (not question or cut.question_id.casefold() == question.casefold())
        )
        if not to_place:
            continue
        found.append(
            _Paper(
                path,
                (" ".join(document.student_name.split()), document.student_id.strip()),
                _source_pdf(path, document.source_pdf),
                tuple(cuts),
                to_place,
            )
        )
    return found


def _key_info(qa_path: Path | None) -> dict[str, tuple[str, float | None]]:
    """question id -> (prompt, points), from the answer key only."""
    if qa_path is None:
        return {}
    from opengrader.core.qa_file import load_qa_markdown

    try:
        document = load_qa_markdown(qa_path)
    except Exception as exc:  # noqa: BLE001 - a broken key is told, not fatal here
        raise AgentError(f"the answer key {qa_path.name} could not be read ({exc}); fix it or move it away first") from exc
    info: dict[str, tuple[str, float | None]] = {}
    for questions in [document.questions, *document.version_questions.values()]:
        for item in questions:
            for part in item.subquestions or [item]:
                info.setdefault(part.id, (part.prompt, float(part.points)))
    return info


def _template_print(class_folder: Path, scanned: Any) -> TemplatePrint | None:
    """The class's blank template(s), when it has any: a page written on one
    keeps its print. Most papers here were written from scratch: None."""
    try:
        exclude = [scanned.scan] if getattr(scanned, "scan", None) is not None else []
        templates = class_templates(class_folder, getattr(scanned, "blank_template", None), exclude=exclude)
        found = TemplatePrint.load(templates, dpi=PAGE_DPI) if templates else None
        return found or None
    except Exception:  # noqa: BLE001 - without it every inked patch is greyed: safe
        return None


def _roster(scanned: Any) -> list[tuple[str, str]]:
    # Every roster file of every folder the class roster could be in (the
    # folders `roster_check.find_class_roster` tries), all of them read: for
    # redaction a name left out of the search is a name left on the page.
    submissions = Path(scanned.submissions).expanduser().resolve()
    folders = [submissions.parent, submissions]
    if scanned.qa_file is not None:
        folders.append(Path(scanned.qa_file).expanduser().resolve().parent)
    return class_identities(*dict.fromkeys(folders))


# -- coordinates ------------------------------------------------------------------


def _segments_json(segments) -> list[dict]:  # noqa: ANN001 - regions.Segment
    return [{"page": s.page, "box": [round(v, 3) for v in s.box]} for s in segments]


def _paper_info(layout: Mapping[str, Any], alias: str) -> dict:
    for paper in layout.get("papers", []):
        if paper["alias"] == alias:
            return paper
    known = ", ".join(p["alias"] for p in layout.get("papers", []))
    raise AgentError(f"no paper {alias!r}; the papers are: {known or 'none'}")


def _usable_pages(paper: Mapping[str, Any]) -> set[int]:
    return {int(p["page"]) for p in paper["pages"] if not p.get("withheld")}


# -- prepare --------------------------------------------------------------------


def prepare(context: PrepareContext) -> Prepared:
    from opengrader.core.class_folder import scan_class_folder
    from opengrader.core.concurrency import file_mtime_ns
    from opengrader.core.pages.freeform import render_pages

    scanned = scan_class_folder(context.class_folder)
    papers = guessed_papers(
        context.class_folder,
        paper=str(context.options.get("paper") or ""),
        question=str(context.options.get("question") or ""),
    )
    if not papers:
        if context.options.get("paper") or context.options.get("question"):
            raise AgentError("no paper has a guessed answer matching that --paper / --question")
        raise AgentError(
            "every answer's place was found from the numbers on the page, so there is nothing "
            "for an assistant to place."
        )
    require_tesseract()  # no override: the pages show student work
    qa_path = scanned.qa_file
    key = _key_info(qa_path)
    roster = _roster(scanned)
    all_identities = list({*roster, *(p.identity for p in papers)})

    templates = _template_print(context.class_folder, scanned)
    not_hidden_pages = 0

    order = list(range(len(papers)))
    random.SystemRandom().shuffle(order)  # the alias must not reveal the file order
    teacher_notes: list[str] = []
    layout_papers: list[dict] = []
    flat_pages: list[dict] = []
    record_papers: dict[str, dict] = {}
    proposal_papers: dict[str, dict] = {}

    for number, index in enumerate(order, start=1):
        paper = papers[index]
        alias = f"P{number:02d}"
        if not paper.pdf.is_file():
            teacher_notes.append(f"{_stem(paper.path)}: its source PDF is missing, so it was left out.")
            continue
        images = render_pages(paper.pdf, PAGE_DPI)
        identities = [paper.identity, *roster]
        # Writing first (grey blocks), then identities (page_redaction), so
        # both apply and its final re-read sees the page as it is sent.
        shown, unmasked = [], set()
        for n, image in enumerate(images, start=1):
            masked = mask_freeform_page(image.convert("RGB"), dpi=PAGE_DPI, templates=templates)
            if masked.image is None:
                unmasked.add(n)
                shown.append(image.convert("RGB"))
                teacher_notes.append(
                    f"{_stem(paper.path)} page {n}: the writing was not greyed out ({masked.reason}); only names, "
                    "IDs, QR codes and long numbers were painted out."
                )
            else:
                shown.append(masked.image)
        not_hidden_pages += len(unmasked)
        results = redact_pages(
            [((alias, n), image, identities) for n, image in enumerate(shown, start=1)],
            max_side=PAGE_MAX_SIDE,
        )
        pages: list[dict] = []
        for n in range(1, len(images) + 1):
            result = results[(alias, n)]
            if result.image is None:
                pages.append({"page": n, "withheld": True, "reason": result.withheld_reason})
                teacher_notes.append(f"{_stem(paper.path)} page {n} was withheld ({result.withheld_reason}).")
                continue
            target = context.folder / PAGES_DIRNAME / f"{alias}-p{n}.png"
            result.image.save(target)
            width, height = result.image.size
            entry = {
                "file": f"{PAGES_DIRNAME}/{target.name}",
                "page": n,
                "width": width,
                "height": height,
                "writing_hidden": n not in unmasked,
            }
            pages.append(entry)
            flat_pages.append({**entry, "paper": alias})
        if all(p.get("withheld") for p in pages):
            for stale in (context.folder / PAGES_DIRNAME).glob(f"{alias}-p*.png"):
                stale.unlink()
            teacher_notes.append(
                f"Every page of {_stem(paper.path)} was withheld, so it was left out: place its answers yourself "
                "(opengrader answer-cuts set)."
            )
            continue

        questions = []
        for cut in paper.questions:
            prompt, points = key.get(cut.question_id, ("", None))
            questions.append(
                {
                    "id": cut.question_id,
                    "prompt": prompt,
                    "points": points,
                    "to_place": cut.question_id in paper.to_place,
                    "cut": {"segments": _segments_json(cut.segments), "by": cut.by, "found": cut.found},
                }
            )
        layout_papers.append({"alias": alias, "page_count": len(images), "pages": pages, "questions": questions})
        record_papers[alias] = {"submission": str(paper.path), "mtime_ns": file_mtime_ns(paper.path)}

    if not layout_papers:
        raise AgentError(
            "every page of every paper that needs a place was withheld or missing, so there is nothing to show "
            "an assistant:\n" + "\n".join(f"  - {line}" for line in teacher_notes)
        )
    check = describe_check(len(roster))
    writing = (
        "Students' writing is greyed out, except the small marks in the left margin where question numbers are "
        "written" + (" and the blank template's print" if templates else "") + "."
    )
    if not_hidden_pages:
        writing += f" On {not_hidden_pages} page(s) it could not be, and those pages show the writing (writing_hidden: false)."
    layout: dict[str, Any] = {
        "redaction": f"{writing} {check}",
        "papers": layout_papers,
        "pages": flat_pages,
        "withheld_pages": sum(1 for p in layout_papers for q in p["pages"] if q.get("withheld")),
    }
    # Last line of defence: nothing a paper or the roster says may be in the task.
    _assert_no_student(json.dumps(layout, ensure_ascii=False), all_identities, "the layout task")
    teacher_notes.insert(0, check)
    teacher_notes.insert(0, writing)
    return Prepared(
        layout=layout,
        marker={"papers": len(layout_papers)},
        record={"papers": record_papers, "teacher_notes": teacher_notes},
        proposal={"papers": proposal_papers},
    )


# -- check and validate -------------------------------------------------------------


def _to_place(paper: Mapping[str, Any]) -> list[str]:
    return [q["id"] for q in paper["questions"] if q.get("to_place")]


def check_shape(layout: dict, proposal: dict) -> None:
    papers = proposal.get("papers")
    if not isinstance(papers, dict):
        raise AgentError("proposal.json has no 'papers' object")
    for alias, entries in papers.items():
        paper = _paper_info(layout, alias)
        usable = _usable_pages(paper)
        if not isinstance(entries, dict):
            raise AgentError(f"{alias}: expected an object of questions")
        for qid, entry in entries.items():
            if qid not in _to_place(paper):
                raise AgentError(
                    f"{alias} has no question {qid!r} to place; the ones to place are: "
                    f"{', '.join(_to_place(paper)) or 'none'}"
                )
            segments = entry.get("segments") if isinstance(entry, dict) else None
            if not isinstance(segments, list) or not segments:
                raise AgentError(f"{alias} {qid}: say where the answer is (at least one page)")
            for item in segments:
                page = item.get("page") if isinstance(item, dict) else None
                if not isinstance(page, int) or isinstance(page, bool) or not 1 <= page <= paper["page_count"]:
                    raise AgentError(f"{alias} {qid}: page {page!r} is not one of this paper's pages (1 to {paper['page_count']})")
                if page not in usable:
                    raise AgentError(
                        f"{alias} page {page} was withheld (it may show the student's name), so you cannot place "
                        "an answer on it; leave that question for the teacher and say so."
                    )
                _clean_box(item.get("box"), f"{alias} {qid} on page {page}")


def _overlap(a: tuple[float, ...], b: tuple[float, ...]) -> bool:
    return min(a[2], b[2]) - max(a[0], b[0]) > _OVERLAP and min(a[3], b[3]) - max(a[1], b[1]) > _OVERLAP


def validate(layout: dict, proposal: dict) -> Validation:
    result = Validation()
    for paper in layout["papers"]:
        alias = paper["alias"]
        proposed = proposal.get("papers", {}).get(alias, {})
        for qid in _to_place(paper):
            if qid not in proposed:
                result.warnings.append(
                    f"{alias} {qid} has no place yet. Place it, or tell the teacher you could not find where it is answered."
                )
        # Where every answer is: the proposed place, else a found cut as it is now.
        # A guess is left out: it deliberately covers whole pages.
        placed: dict[str, list[dict]] = {}
        for question in paper["questions"]:
            qid = question["id"]
            if qid in proposed:
                placed[qid] = proposed[qid]["segments"]
            elif not question["to_place"] and question["cut"]["found"]:
                placed[qid] = question["cut"]["segments"]
        ids = sorted(proposed)
        for qid in ids:
            for other, segments in placed.items():
                if other == qid or (other in proposed and other < qid):
                    continue
                if any(
                    a["page"] == b["page"] and _overlap(tuple(a["box"]), tuple(b["box"]))
                    for a in proposed[qid]["segments"]
                    for b in segments
                ):
                    result.warnings.append(f"{alias}: the places for {qid} and {other} overlap on a page.")
    return result


# -- the assistant's one write ------------------------------------------------


def set_cut(folder: Path, paper: str, question: str, pages: str = "", *, clear: bool = False) -> Validation:
    """Place (or `clear`) one question's answer on one paper.

    `pages` is the `answer-cuts set --pages` syntax: `2`, `2-3`, `2:0.4-0.85`,
    several with commas (`2:0.6-1,3:0-0.3`).
    """

    def change(layout: dict, proposal: dict) -> None:
        info = _paper_info(layout, paper)
        if question not in _to_place(info):
            raise AgentError(
                f"{paper} has no question {question!r} to place; the ones to place are: "
                f"{', '.join(_to_place(info)) or 'none'}"
            )
        entries = proposal.setdefault("papers", {}).setdefault(paper, {})
        if clear:
            entries.pop(question, None)
            return
        if not pages:
            raise AgentError("give --pages, e.g. 2:0.40-0.85 (or --clear)")
        try:
            segments = parse_pages(pages)
        except RegionError as exc:
            raise AgentError(str(exc)) from None
        entries[question] = {"segments": [{"page": s.page, "box": [round(v, 4) for v in s.box]} for s in segments]}

    return edit_proposal(folder, change)


# -- preview --------------------------------------------------------------------


def preview(folder: Path, layout: dict, proposal: dict) -> list[Path]:
    from PIL import Image, ImageDraw

    pages_dir = folder / PAGES_DIRNAME
    for stale in pages_dir.glob("proposal-P*-p*.png"):
        stale.unlink()
    written: list[Path] = []
    for alias, entries in proposal.get("papers", {}).items():
        by_page: dict[int, list[tuple[str, list[float]]]] = {}
        for qid, entry in entries.items():
            for segment in entry["segments"]:
                by_page.setdefault(int(segment["page"]), []).append((qid, segment["box"]))
        for page, boxes in sorted(by_page.items()):
            source = pages_dir / f"{alias}-p{page}.png"
            if not source.is_file():
                raise AgentError(f"{source.name} is missing from pages/")
            with Image.open(source) as opened:
                image = opened.convert("RGB")
            draw = ImageDraw.Draw(image)
            width, height = image.size
            for qid, (x0, y0, x1, y1) in boxes:
                corners = (x0 * width, y0 * height, x1 * width - 1, y1 * height - 1)
                draw.rectangle(corners, outline=(220, 30, 30), width=4)
                draw.text((corners[0] + 8, corners[1] + 6), qid, fill=(220, 30, 30))
            target = pages_dir / f"proposal-{alias}-p{page}.png"
            image.save(target)
            written.append(target)
    return written


# -- teacher: review and use --------------------------------------------------


def _where(segments: list[dict]) -> str:
    parts = []
    for s in segments:
        x0, y0, x1, y1 = s["box"]
        parts.append(f"page {s['page']}" + ("" if (y0, y1) == (0.0, 1.0) else f" from {y0:.0%} to {y1:.0%} of the way down"))
    return ", ".join(parts)


def _plan(context: ApplyContext) -> list[tuple[str, Path, str, list[dict]]]:
    """(alias, submission file, question id, segments) in each paper's order."""
    plan = []
    for paper in context.layout["papers"]:
        alias = paper["alias"]
        recorded = context.record.get("papers", {}).get(alias)
        proposed = context.proposal.get("papers", {}).get(alias, {})
        if not recorded:
            continue
        for question in paper["questions"]:
            if question["id"] in proposed:
                plan.append((alias, Path(recorded["submission"]), question["id"], proposed[question["id"]]["segments"]))
    return plan


def describe(context: ApplyContext) -> list[str]:
    plan = _plan(context)
    if not plan:
        return ["The assistant has not placed any answer yet."]
    lines = [f"{len(plan)} answer(s) would be placed from the assistant's proposal:"]
    for alias, path, qid, segments in plan:
        lines.append(f"  {_stem(path)} {qid}: {_where(segments)}")
    lines.append(
        "Each answer is cut again from the student's own pages and its reading is cleared (it read the old crop), "
        "so those answers need reading again; grades already given are kept. Papers saved since this folder was "
        "made, and answers you placed by hand, are left alone."
    )
    return lines


def apply(context: ApplyContext) -> ApplyResult:
    from opengrader.core.concurrency import ConcurrentModificationError, file_mtime_ns
    from opengrader.core.pages.freeform import Segment
    from opengrader.core.pages.regions import question_cuts, set_question_cut

    plan = _plan(context)
    if not plan:
        raise AgentError("the assistant has not placed any answer yet")
    records = json.loads(json.dumps(context.record.get("papers", {})))
    applied: list[str] = []
    skipped: list[str] = []
    stale: set[str] = set()
    for alias, path, qid, segments in plan:
        label = f"{_stem(path)} {qid}"
        recorded = records[alias]
        if alias in stale:
            skipped.append(f"{label}: the paper changed since the folder was made")
            continue
        if not path.is_file() or file_mtime_ns(path) != recorded["mtime_ns"]:
            stale.add(alias)
            skipped.append(f"{label}: changed since the folder was made, so it was not touched")
            continue
        try:
            if any(cut.question_id == qid and cut.by == "person" for cut in question_cuts(path)):
                skipped.append(f"{label}: you placed it by hand since; kept as it is")
                continue
            result = set_question_cut(
                path,
                qid,
                [Segment(int(s["page"]), tuple(s["box"])) for s in segments],  # type: ignore[arg-type]
                expected_mtime_ns=recorded["mtime_ns"],
                by="assistant",
            )
        except ConcurrentModificationError:
            stale.add(alias)
            skipped.append(f"{label}: changed since the folder was made, so it was not touched")
            continue
        except (RegionError, OSError, ValueError) as exc:
            skipped.append(f"{label}: {exc}")
            continue
        recorded["mtime_ns"] = result.mtime_ns
        applied.append(label)
    lines = [
        f"Placed {len(applied)} answer(s) from the assistant's proposal. Their old readings were cleared, so they need "
        "reading again; the crops shown when grading are the new ones, and grades already given are kept."
    ]
    if skipped:
        lines.append("Not placed:")
        lines += [f"  - {line}" for line in skipped]
    return ApplyResult("\n".join(lines), {"papers": records, "applied": applied, "skipped": skipped})


# -- the assistant's command ----------------------------------------------------


def _cut_command() -> "click.Command":
    import click

    from opengrader.cli import CONTEXT_SETTINGS

    @click.command("cut", context_settings=CONTEXT_SETTINGS)
    @click.option("--paper", required=True, help="The paper, e.g. P03.")
    @click.option("--question", required=True, help="The question id, e.g. q4.")
    @click.option("--pages", "pages", default="", help="Where the answer is: 2, 2-3, 2:0.40-0.85, or several: 2:0.6-1,3:0-0.3.")
    @click.option("--clear", is_flag=True, help="Remove this question's proposed place.")
    def cut(paper: str, question: str, pages: str, clear: bool) -> None:
        """Place (or clear) one question's answer on one paper."""
        try:
            result = set_cut(find_packet_root(kind=KIND_LAYOUT), paper, question, pages, clear=clear)
        except AgentError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            sys.exit(2)
        print(f"{paper} {question}: saved.")
        for line in result.errors:
            print(f"  error: {line}")
        for line in result.warnings:
            print(f"  warning: {line}")

    return cut


def _mcp_cut(folder: Path, args: Mapping[str, Any]) -> dict:
    result = set_cut(
        folder,
        str(args["paper"]),
        str(args["question"]),
        str(args.get("pages") or ""),
        clear=bool(args.get("clear")),
    )
    return {"saved": True, **result.to_json()}


_MCP_TOOL = {
    "name": "layout_cut",
    "description": (
        "Place one question's answer on one paper. pages says where it is, as page numbers and "
        "fractions (0 to 1) of the way down the page: \"2\" (all of page 2), \"2:0.40-0.85\" (page 2 "
        "from 40% to 85% down), several with commas for an answer that runs over pages: "
        "\"2:0.6-1,3:0-0.3\". A place starts at the question's number and ends just before the "
        "next answer. clear=true removes your place for that question. Opengrader checks it now "
        "and tells you what is still wrong."
    ),
    "inputSchema": {
        "type": "object",
        "properties": {
            "paper": {"type": "string", "description": "A paper alias from layout_show, e.g. P03."},
            "question": {"type": "string", "description": "A question id to place, e.g. q4."},
            "pages": {"type": "string", "description": "e.g. 2:0.40-0.85"},
            "clear": {"type": "boolean"},
        },
        "required": ["paper", "question"],
        "additionalProperties": False,
    },
}

PURPOSE_SPEC = Purpose(
    name=PURPOSE,
    title="where answers are on a paper",
    guide="agent-layout-cuts.md",
    prepare=prepare,
    check_shape=check_shape,
    validate=validate,
    describe=describe,
    apply=apply,
    preview=preview,
    cli_command=_cut_command,
    mcp_tool=_MCP_TOOL,
    mcp_call=_mcp_cut,
)
register_purpose(PURPOSE_SPEC)
