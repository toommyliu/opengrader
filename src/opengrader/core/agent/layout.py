"""A layout folder: an assistant helps with where things are on a page, never with grades.

Three jobs share this module's folder shape (the *purposes*):

* `regions` - draw the answer boxes on a blank assignment Opengrader did not
  print (`layout_regions.py`);
* `split` - say where each paper starts in the scan (`layout_split.py`);
* `cuts` - fix the cut of papers whose answers were found by guessing
  (`layout_cuts.py`).

Like the answer-key folder, a layout folder is made *beside* the class
folder, never inside it, and the assistant only ever *proposes*: it writes
`proposal.json` through `opengrader agent layout ...` (or the MCP tools), each
write checked, and Opengrader applies it only when the teacher says yes
(`use_layout`), through the same code a hand fix uses.

What is in the folder::

    .opengrader/agent.json   marker: kind "layout", purpose, folder_id, ...
    AGENTS.md / CLAUDE.md    the instructions (guides/agent-layout-<purpose>.md)
    .claude/settings.json    fences Claude Code out of the class folder
    layout.json              the task, written by Opengrader; read-only
    pages/                   the PNG images the assistant looks at
    proposal.json            the assistant's answer, written only by commands

Anything identifying or for the teacher only (where the class folder is,
which file the folder was made from, what `use` wrote) is kept in the class
folder instead: `<class>/.opengrader/agent-layout/<folder_id>.json`.

Adding a purpose: write `layout_<name>.py` that builds a `Purpose` and calls
`register_purpose` on import, then add the import to `ensure_purposes`.
"""

from __future__ import annotations

import copy
import json
import os
import re
import secrets
import shutil
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import TYPE_CHECKING, Any

from .assistant_settings import write_assistant_settings
from .common import (
    AGENT_FORMAT,
    AGENT_MARKER_FILENAME,
    CLAUDE_FILENAME,
    INSTRUCTIONS_FILENAME,
    KIND_LAYOUT,
    AgentError,
    guide_text,
    read_marker,
    refuse_workspace,
    self_command,
)

if TYPE_CHECKING:  # pragma: no cover
    import click

__all__ = [
    "LAYOUT_FILENAME",
    "PAGES_DIRNAME",
    "PROPOSAL_FILENAME",
    "ApplyContext",
    "ApplyResult",
    "LayoutFolder",
    "LayoutFolderInfo",
    "LayoutReview",
    "Prepared",
    "PrepareContext",
    "Purpose",
    "Validation",
    "atomic_write_json",
    "check_proposal",
    "delete_layout_folder",
    "edit_proposal",
    "ensure_purposes",
    "find_class_folder",
    "get_purpose",
    "layout_folders",
    "layout_image",
    "layout_images",
    "layout_preview",
    "layout_summary",
    "open_layout_folder",
    "prepare_layout_folder",
    "purposes",
    "read_layout",
    "read_proposal",
    "register_purpose",
    "review_layout",
    "stale_layout_folders",
    "teacher_record",
    "use_layout",
    "write_proposal",
]

LAYOUT_FILENAME = "layout.json"
PROPOSAL_FILENAME = "proposal.json"
PAGES_DIRNAME = "pages"
RECORD_DIRNAME = "agent-layout"
LAYOUT_FORMAT = 1

COORDINATES = (
    "Boxes are x0,y0,x1,y1 as fractions of the page image (0 to 1), measured from "
    "the top-left corner: x to the right, y downward."
)

_IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp"}
# Pictures the assistant's own `preview` writes; always viewable:
# `proposal-p2.png` (one set of pages) or `proposal-P03-p2.png` (a paper of
# the `cuts` job). Anchored, with no separator allowed, so a name can never
# point outside `pages/`.
_PREVIEW_RE = re.compile(r"^proposal-(?:P\d{2,4}-)?p\d+\.png$")


# -- what a purpose provides ---------------------------------------------------


@dataclass
class Validation:
    """What checking a proposal found.

    `errors` stop `use`; `warnings` are for the assistant to fix or explain;
    `notes` are for the teacher only (things the assistant cannot do anything
    about, so `check` does not show them).
    """

    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors

    def to_json(self) -> dict[str, list[str]]:
        return {"errors": self.errors, "warnings": self.warnings}


@dataclass(frozen=True)
class LayoutFolder:
    """A layout folder, as the marker describes it."""

    path: Path
    purpose: str
    folder_id: str


@dataclass(frozen=True)
class PrepareContext:
    """What a purpose's `prepare` is given. `folder` exists and is empty apart
    from `.opengrader/` and `pages/`; write images into `pages/` only."""

    class_folder: Path
    folder: Path
    options: Mapping[str, Any]


@dataclass
class Prepared:
    """What a purpose's `prepare` hands back.

    layout    the purpose's facts for `layout.json` (it must include `pages`:
              a list of `{"file": "pages/x.png", "page": n, "width": px, "height": px}`)
    marker    extra non-identifying marker fields
    record    teacher-side facts (paths, hashes) for the class folder's record
    proposal  the starting `proposal.json` content (without the `purpose` key)
    """

    layout: dict[str, Any]
    marker: dict[str, Any] = field(default_factory=dict)
    record: dict[str, Any] = field(default_factory=dict)
    proposal: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ApplyContext:
    """What `describe` and `apply` are given (teacher side)."""

    folder: LayoutFolder
    layout: dict[str, Any]
    proposal: dict[str, Any]
    class_folder: Path
    record: dict[str, Any]
    replace: bool = False


@dataclass(frozen=True)
class ApplyResult:
    message: str
    record_update: dict[str, Any] = field(default_factory=dict)
    # Set by `use_layout`, not by a purpose: the folder was removed after the apply.
    deleted: bool = False


@dataclass(frozen=True)
class Purpose:
    """Everything one layout job plugs into the framework.

    name          "regions" / "split" / "cuts"; also the folder and guide name
    title         a few plain words for the teacher ("answer boxes")
    guide         the shipped guide copied into AGENTS.md
    prepare       (PrepareContext) -> Prepared; refuse with AgentError
    check_shape   (layout, proposal) -> None; raise AgentError for a proposal that
                  is malformed (runs on every write, so a bad one is never saved)
    validate      (layout, proposal) -> Validation; what is still wrong or odd
    describe      (ApplyContext) -> list[str]; plain-words "what would change"
    apply         (ApplyContext) -> ApplyResult; refuse with AgentError
    preview       optional (folder, layout, proposal) -> list[Path]; draw the
                  proposal onto pages/proposal-p<N>.png
    cli_command   optional () -> click.Command; the assistant's "set" command,
                  added under `agent layout` (built lazily: click is imported there)
    mcp_tool      optional MCP tool spec (see mcp._tool) for the "set" operation
    mcp_call      optional (folder_path, arguments) -> JSON-able result for it
    """

    name: str
    title: str
    guide: str
    prepare: Callable[[PrepareContext], Prepared]
    check_shape: Callable[[dict, dict], None]
    validate: Callable[[dict, dict], Validation]
    describe: Callable[[ApplyContext], list[str]]
    apply: Callable[[ApplyContext], ApplyResult]
    preview: Callable[[Path, dict, dict], list[Path]] | None = None
    cli_command: Callable[[], "click.Command"] | None = None
    mcp_tool: dict | None = None
    mcp_call: Callable[[Path, Mapping[str, Any]], Any] | None = None


_REGISTRY: dict[str, Purpose] = {}


def register_purpose(purpose: Purpose) -> None:
    _REGISTRY[purpose.name] = purpose


def ensure_purposes() -> None:
    """Import every purpose module so each has registered itself.

    Imported here, not at the top, so `layout.py` never imports a module that
    imports it back. A new purpose adds one line.
    """
    from . import layout_regions  # noqa: F401

    for name in ("layout_split", "layout_cuts"):
        try:
            __import__(f"{__package__}.{name}")
        except ModuleNotFoundError as exc:
            # Only "that purpose is not written yet"; a real bug inside it must show.
            if exc.name != f"{__package__}.{name}":
                raise


def purposes() -> dict[str, Purpose]:
    ensure_purposes()
    return dict(_REGISTRY)


def get_purpose(name: str) -> Purpose:
    ensure_purposes()
    purpose = _REGISTRY.get(name)
    if purpose is None:
        known = ", ".join(sorted(_REGISTRY)) or "none"
        raise AgentError(f"no layout job called {name!r} (available: {known})")
    return purpose


# -- small file helpers --------------------------------------------------------


def _now() -> str:
    # Microseconds, not seconds: `layout_folders` sorts by this stamp, and two
    # folders made in the same second would otherwise come back in either order.
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def atomic_write_json(path: Path, data: object) -> None:
    """Write beside the target and swap, so a crash never leaves half a file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    temporary.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    temporary.replace(path)


def _read_json(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise AgentError(f"cannot read {path.name}: {exc}") from exc
    if not isinstance(data, dict):
        raise AgentError(f"{path.name} is not a JSON object")
    return data


def _unique(parent: Path, name: str) -> Path:
    candidate, counter = parent / name, 2
    while candidate.exists():
        candidate, counter = parent / f"{name}-{counter}", counter + 1
    return candidate


# -- assistant side: open, read, write ----------------------------------------


def open_layout_folder(path: str | Path) -> LayoutFolder:
    """The layout folder at `path` (the folder itself, not a folder inside it)."""
    folder = Path(path).expanduser().resolve()
    try:
        marker = read_marker(folder)
    except (OSError, ValueError) as exc:
        raise AgentError(f"{folder} is not an assistant folder") from exc
    if str(marker.get("kind", "")) != KIND_LAYOUT:
        raise AgentError(f"{folder} is not a layout folder")
    return LayoutFolder(folder, str(marker.get("purpose", "")), str(marker.get("folder_id", "")))


def read_layout(folder: Path) -> dict:
    return _read_json(folder / LAYOUT_FILENAME)


def read_proposal(folder: Path) -> dict:
    return _read_json(folder / PROPOSAL_FILENAME)


def write_proposal(folder: Path, proposal: dict) -> Validation:
    """Save `proposal` after the purpose accepts its shape; return what is still wrong.

    A proposal that is merely unfinished (a question with no box yet) is saved;
    one that is malformed (a box off the page, an unknown question) raises
    and leaves the saved file untouched.
    """
    handle = open_layout_folder(folder)
    purpose = get_purpose(handle.purpose)
    layout = read_layout(handle.path)
    proposal = dict(proposal)
    proposal["purpose"] = handle.purpose
    purpose.check_shape(layout, proposal)
    proposal["updated_at"] = _now()
    atomic_write_json(handle.path / PROPOSAL_FILENAME, proposal)
    return purpose.validate(layout, proposal)


def edit_proposal(folder: Path, change: Callable[[dict, dict], None]) -> Validation:
    """Read the proposal, let `change(layout, proposal)` edit a copy, validate, save.

    `change` raises AgentError for a bad request; nothing is written then.
    """
    handle = open_layout_folder(folder)
    layout = read_layout(handle.path)
    proposal = copy.deepcopy(read_proposal(handle.path))
    change(layout, proposal)
    return write_proposal(handle.path, proposal)


def check_proposal(folder: Path) -> Validation:
    handle = open_layout_folder(folder)
    purpose = get_purpose(handle.purpose)
    layout, proposal = read_layout(handle.path), read_proposal(handle.path)
    purpose.check_shape(layout, proposal)
    return purpose.validate(layout, proposal)


def layout_summary(folder: Path) -> dict:
    """The task and the current proposal, for `show`."""
    handle = open_layout_folder(folder)
    return {
        "purpose": handle.purpose,
        "layout": read_layout(handle.path),
        "proposal": read_proposal(handle.path),
    }


def layout_preview(folder: Path) -> list[Path]:
    """Draw the current proposal onto `pages/proposal-p<N>.png`; return the files."""
    handle = open_layout_folder(folder)
    purpose = get_purpose(handle.purpose)
    if purpose.preview is None:
        raise AgentError(f"a {purpose.name} folder has no preview")
    return purpose.preview(handle.path, read_layout(handle.path), read_proposal(handle.path))


def layout_images(folder: Path) -> list[str]:
    """The picture file names the assistant may look at: those `layout.json`
    lists, plus its own previews that exist."""
    layout = read_layout(folder)
    names = [Path(str(page["file"])).name for page in layout.get("pages", []) if isinstance(page, dict) and "file" in page]
    pages = folder / PAGES_DIRNAME
    if pages.is_dir():
        names += sorted(p.name for p in pages.iterdir() if _PREVIEW_RE.match(p.name) and p.is_file())
    return list(dict.fromkeys(names))


def layout_image(folder: Path, name: str) -> Path:
    """The file for a page name from `layout.json`. Any other name is refused,
    so a tool can never be pointed at a path outside `pages/`."""
    wanted = Path(str(name).strip()).name
    if wanted not in layout_images(folder):
        raise AgentError(f"no page image {name!r}; the ones to look at are: {', '.join(layout_images(folder))}")
    path = folder / PAGES_DIRNAME / wanted
    if not path.is_file() or path.suffix.lower() not in _IMAGE_SUFFIXES:
        raise AgentError(f"{wanted} is not there; ask the teacher to make the folder again")
    return path


# -- teacher side: the record in the class folder -----------------------------


def _record_dir(class_folder: Path) -> Path:
    return class_folder / ".opengrader" / RECORD_DIRNAME


def teacher_record(class_folder: str | Path, folder_id: str) -> dict:
    path = _record_dir(Path(class_folder)) / f"{folder_id}.json"
    if not path.is_file():
        raise AgentError(
            f"this class has no record of making that folder (looked for {path.name}); "
            "it was made from another class, or its record was removed"
        )
    return _read_json(path)


def _write_record(class_folder: Path, record: dict) -> None:
    atomic_write_json(_record_dir(class_folder) / f"{record['folder_id']}.json", record)


def find_class_folder(folder: str | Path, class_folder: str | Path | None = None) -> Path:
    """The class this folder was made for: given, or the folder beside it whose
    name the folder's own name starts with (`class-ai-regions` -> `class`),
    confirmed by the record in it."""
    handle = open_layout_folder(folder)
    if class_folder:
        found = Path(class_folder).expanduser().resolve()
        teacher_record(found, handle.folder_id)
        return found
    name = handle.path.name
    marker = f"-ai-{handle.purpose}"
    base = name.split(marker)[0] if marker in name else ""
    candidate = handle.path.parent / base
    if base and candidate.is_dir():
        try:
            teacher_record(candidate, handle.folder_id)
            return candidate
        except AgentError:
            pass
    raise AgentError("say which class folder this was made for (--class-folder)")


# -- teacher side: prepare ------------------------------------------------------


def prepare_layout_folder(
    purpose: str,
    class_folder: str | Path,
    *,
    output: str | Path | None = None,
    run_as: str = "",
    **options: Any,
) -> LayoutFolder:
    """Make a layout folder for `purpose` beside `class_folder`.

    `options` go to the purpose's `prepare` (for `regions`: `template`,
    `force`). Nothing is left behind when the purpose refuses.
    """
    job = get_purpose(purpose)
    klass = Path(class_folder).expanduser().resolve()
    if not klass.is_dir():
        raise AgentError(f"{klass} is not a folder")
    refuse_workspace(klass)
    if output:
        parent = Path(output).expanduser().resolve()
        parent.mkdir(parents=True, exist_ok=True)
        folder = _unique(parent, f"ai-{purpose}")
    else:
        folder = _unique(klass.parent, f"{klass.name}-ai-{purpose}")
    if folder == klass or klass in folder.parents:
        raise AgentError("the layout folder cannot be made inside the class folder")

    folder_id = secrets.token_hex(8)
    (folder / ".opengrader").mkdir(parents=True)
    (folder / PAGES_DIRNAME).mkdir()
    try:
        prepared = job.prepare(PrepareContext(klass, folder, options))
        created = _now()
        marker = {
            "agent_format": AGENT_FORMAT,
            "kind": KIND_LAYOUT,
            "purpose": purpose,
            "created_at": created,
            "folder_id": folder_id,
            **prepared.marker,
        }
        layout = {
            "format": LAYOUT_FORMAT,
            "purpose": purpose,
            "coordinates": COORDINATES,
            **prepared.layout,
        }
        proposal = {"purpose": purpose, **prepared.proposal}
        job.check_shape(layout, proposal)
        atomic_write_json(folder / LAYOUT_FILENAME, layout)
        atomic_write_json(folder / PROPOSAL_FILENAME, proposal)

        command = run_as or self_command()
        (folder / INSTRUCTIONS_FILENAME).write_text(
            guide_text(job.guide).replace("{og}", command), encoding="utf-8"
        )
        (folder / CLAUDE_FILENAME).write_text(f"@{INSTRUCTIONS_FILENAME}\n", encoding="utf-8")
        write_assistant_settings(folder, class_folder=klass, run_as=command)
        # The marker goes last: a folder without one is not found by anything.
        atomic_write_json(folder / ".opengrader" / AGENT_MARKER_FILENAME, marker)
        _write_record(
            klass,
            {
                "folder_id": folder_id,
                "purpose": purpose,
                "folder": str(folder),
                "created_at": created,
                "applied_at": "",
                **prepared.record,
            },
        )
    except BaseException:
        shutil.rmtree(folder, ignore_errors=True)
        raise
    return LayoutFolder(folder, purpose, folder_id)


# -- teacher side: review, use, delete, list ---------------------------------


@dataclass(frozen=True)
class LayoutReview:
    lines: list[str]
    validation: Validation


def _teacher_context(folder: str | Path, class_folder: str | Path | None, replace: bool = False) -> tuple[Purpose, ApplyContext]:
    handle = open_layout_folder(folder)
    klass = find_class_folder(handle.path, class_folder)
    layout, proposal = read_layout(handle.path), read_proposal(handle.path)
    purpose = get_purpose(handle.purpose)
    # A hand-edited proposal.json is checked the same as a written one.
    purpose.check_shape(layout, proposal)
    return purpose, ApplyContext(handle, layout, proposal, klass, teacher_record(klass, handle.folder_id), replace)


def review_layout(folder: str | Path, class_folder: str | Path | None = None) -> LayoutReview:
    """What the proposal would change, in plain words, and what is still wrong."""
    purpose, context = _teacher_context(folder, class_folder)
    return LayoutReview(purpose.describe(context), purpose.validate(context.layout, context.proposal))


def use_layout(
    folder: str | Path,
    class_folder: str | Path | None = None,
    *,
    replace: bool = False,
    keep: bool = False,
) -> ApplyResult:
    """Check the proposal again and apply it (teacher only); remember when.

    Once it is applied the folder has done its job, and it holds pictures of
    student pages, so it is deleted (`keep=True` leaves it, e.g. to look at it
    again). The class keeps the small record of what was applied, with
    `deleted_at`. A proposal that fails to apply never deletes anything, and a
    folder that cannot be deleted does not undo the apply: the result says so."""
    purpose, context = _teacher_context(folder, class_folder, replace)
    validation = purpose.validate(context.layout, context.proposal)
    if not validation.ok:
        raise AgentError("the proposal is not ready:\n" + "\n".join(f"  - {line}" for line in validation.errors))
    result = purpose.apply(context)
    record = {**context.record, **result.record_update, "applied_at": _now()}
    _write_record(context.class_folder, record)
    if keep:
        return result
    try:
        delete_layout_folder(context.folder.path, context.class_folder)
    except (AgentError, OSError) as exc:
        note = f"The folder with the page pictures could not be deleted ({exc}); the change was still applied. Delete it yourself: {context.folder.path}"
        return _with_note(result, note, deleted=False)
    _write_record(context.class_folder, {**record, "deleted_at": _now()})
    return _with_note(result, "The folder with the page pictures was deleted.", deleted=True)


def _with_note(result: ApplyResult, note: str, *, deleted: bool) -> ApplyResult:
    return ApplyResult(f"{result.message} {note}", result.record_update, deleted)


@dataclass(frozen=True)
class LayoutFolderInfo:
    path: Path
    purpose: str
    folder_id: str
    created_at: str
    applied_at: str


def layout_folders(class_folder: str | Path) -> list[LayoutFolderInfo]:
    """The layout folders this class made that are still on disk, newest first."""
    found: list[LayoutFolderInfo] = []
    directory = _record_dir(Path(class_folder))
    if not directory.is_dir():
        return found
    for path in directory.glob("*.json"):
        if path.name.startswith("."):
            continue
        try:
            record = _read_json(path)
        except AgentError:
            continue
        folder = Path(str(record.get("folder", "")))
        if record.get("folder_id") and (folder / ".opengrader" / AGENT_MARKER_FILENAME).is_file():
            found.append(
                LayoutFolderInfo(
                    folder,
                    str(record.get("purpose", "")),
                    str(record["folder_id"]),
                    str(record.get("created_at", "")),
                    str(record.get("applied_at", "")),
                )
            )
    return sorted(found, key=lambda item: item.created_at, reverse=True)


def _parse_stamp(stamp: str) -> datetime | None:
    """`created_at` as written now (microseconds) or by older records (seconds)."""
    try:
        when = datetime.fromisoformat(stamp)
    except ValueError:
        return None
    return when if when.tzinfo else when.replace(tzinfo=timezone.utc)


def stale_layout_folders(
    class_folder: str | Path,
    *,
    days: int = 7,
    now: datetime | None = None,
    purposes: tuple[str, ...] | None = None,
) -> list[LayoutFolderInfo]:
    """Folders still on disk that were never applied and are older than `days`
    (`purposes` limits which kinds count). Reads only the small record files."""
    moment = now or datetime.now(timezone.utc)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    cutoff = moment - timedelta(days=days)
    stale = []
    for info in layout_folders(class_folder):
        if info.applied_at or (purposes is not None and info.purpose not in purposes):
            continue
        created = _parse_stamp(info.created_at)
        if created is not None and created < cutoff:
            stale.append(info)
    return stale


def delete_layout_folder(folder: str | Path, class_folder: str | Path) -> None:
    """Remove a folder this class made (teacher only): never a path that merely
    looks like one. The class's record stays, so it still says what was applied."""
    target = Path(folder).expanduser().resolve()
    known = {info.path.resolve() for info in layout_folders(class_folder)}
    if target not in known:
        raise AgentError(f"{target} is not a layout folder made from this class")
    shutil.rmtree(target)
