"""A Canvas "Download Submissions" zip, or the folder it unzips to, as one PDF
per student.

Canvas renames every uploaded file in that zip to
`<name>[_late]_<user id>_<submission id>_<original name>`, where `<name>` is
the student's sortable name squashed to letters (`Smith, John` →
`smithjohn`). That name says who uploaded the file far more reliably than
handwriting on the page, so the PDFs written here keep it:
`<name>[_late]_<user id>_<submission id>.pdf`, which `canvas_file_identity`
reads back during extraction.

A student may upload several files (a PDF per page, or phone photos); they are
joined in their original names' order. Photos are straightened the way
photo-import does it. Anything else (a Word file, a text entry) is skipped and
reported, because it cannot be cropped into answers.

Nothing in the source is changed: a zip is read in place, never unpacked
beside itself, and the output folder holds only what this module wrote.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import re
import tempfile
import unicodedata
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Iterable, Sequence

__all__ = [
    "CANVAS_IMPORT_FILENAME",
    "CanvasFileName",
    "CanvasImportError",
    "CanvasImportReport",
    "CanvasStudentPdf",
    "SkippedUpload",
    "canvas_file_identity",
    "canvas_source_fingerprint",
    "canvas_user_ids",
    "import_canvas_download",
    "looks_like_canvas_download",
    "match_canvas_student",
    "parse_canvas_filename",
]

# Beside the PDFs written: which source they came from and what each was made of.
CANVAS_IMPORT_FILENAME = "canvas-import.json"
_STATE_DIRNAME = ".opengrader"

# `smithjohn_late_123456_7890123_Quiz 1-1.pdf` (the stem is matched). The user
# and submission numbers are both required: a file a teacher named by hand
# (`quiz_1_alice.pdf`) never has two runs of digits in those places.
_CANVAS_STEM = re.compile(
    r"^(?P<name>[^\W\d_]+)"
    r"(?:_(?P<late>late))?"
    r"_(?P<user>\d{3,})"
    r"_(?P<submission>\d{3,})"
    r"(?:_(?P<original>.*))?$",
    re.IGNORECASE,
)
# What Canvas writes in place of a name when grading is anonymous.
_ANONYMOUS_NAMES = frozenset({"anon", "anonymous"})
# A download whose files are mostly (not all: a stray README) Canvas's.
_CANVAS_SHARE = 0.8

PDF_SUFFIXES = frozenset({".pdf"})
IMAGE_SUFFIXES = frozenset({".jpg", ".jpeg", ".png", ".heic", ".heif"})
_SKIP_REASONS = {
    ".doc": "a Word file",
    ".docx": "a Word file",
    ".pages": "a Pages file",
    ".odt": "a text document",
    ".rtf": "a text document",
    ".txt": "a plain-text file",
    ".html": "a text entry typed into Canvas",
    ".htm": "a text entry typed into Canvas",
}

# A zip member larger than this is not a student's upload (or is a zip bomb).
_MAX_MEMBER_BYTES = 300 * 1024 * 1024
_MAX_TOTAL_BYTES = 4 * 1024 * 1024 * 1024


class CanvasImportError(RuntimeError):
    """The source cannot be read as a Canvas download at all."""


@dataclass(frozen=True)
class CanvasFileName:
    """What a Canvas download's file name says about its upload."""

    name_key: str  # letters only, lower case; "" when grading was anonymous
    user_id: str
    submission_id: str
    late: bool = False
    original: str = ""

    @property
    def stem(self) -> str:
        """The stem of the one PDF written for this student."""
        name = self.name_key or "anonymous"
        late = "_late" if self.late else ""
        return f"{name}{late}_{self.user_id}_{self.submission_id}"


def parse_canvas_filename(filename: str) -> CanvasFileName | None:
    """`filename`'s Canvas parts, or None when Canvas did not name it."""
    path = Path(filename)
    match = _CANVAS_STEM.match(path.stem)
    if match is None:
        return None
    name = _letters(match.group("name"))
    if name in _ANONYMOUS_NAMES:
        name = ""
    original = match.group("original") or ""
    if original:
        original += path.suffix
    return CanvasFileName(
        name_key=name,
        user_id=match.group("user"),
        submission_id=match.group("submission"),
        late=bool(match.group("late")),
        original=original,
    )


def _letters(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text or "")
    plain = "".join(char for char in decomposed if not unicodedata.combining(char))
    return "".join(char for char in plain.casefold() if char.isalpha())


# ---------------------------------------------------------------- detection


def _usable_name(name: str) -> bool:
    base = name.rsplit("/", 1)[-1]
    return bool(base) and not base.startswith(".") and not name.startswith("__MACOSX/")


def _zip_entries(path: Path) -> list[zipfile.ZipInfo]:
    try:
        with zipfile.ZipFile(path) as archive:
            return [
                info
                for info in archive.infolist()
                if not info.is_dir() and _usable_name(info.filename)
            ]
    except (OSError, zipfile.BadZipFile):
        return []


def _folder_entries(path: Path) -> list[Path]:
    try:
        children = sorted(path.iterdir())
    except OSError:
        return []
    return [child for child in children if child.is_file() and _usable_name(child.name)]


def _upload_names(path: Path) -> list[str]:
    if path.is_file() and path.suffix.lower() == ".zip":
        return [info.filename.rsplit("/", 1)[-1] for info in _zip_entries(path)]
    if path.is_dir():
        return [child.name for child in _folder_entries(path)]
    return []


def looks_like_canvas_download(path: str | Path) -> bool:
    """True for a zip or a folder whose files are (nearly all) named by Canvas."""
    names = _upload_names(Path(path))
    if not names:
        return False
    parsed = sum(1 for name in names if parse_canvas_filename(name) is not None)
    return parsed >= 1 and parsed / len(names) >= _CANVAS_SHARE


def canvas_file_identity(pdf_path: str | Path) -> CanvasFileName | None:
    """Who Canvas says uploaded `pdf_path`, when its folder is a Canvas
    download (or what `import_canvas_download` made of one). A lone file
    that only happens to look like Canvas's naming is not trusted."""
    path = Path(pdf_path)
    parsed = parse_canvas_filename(path.name)
    if parsed is None or not looks_like_canvas_download(path.parent):
        return None
    return parsed


def canvas_source_fingerprint(path: str | Path) -> str:
    """Changes when any upload in the download changes (name, size, time)."""
    source = Path(path)
    digest = hashlib.sha256()
    if source.is_file():
        for info in _zip_entries(source):
            digest.update(f"{info.filename}\0{info.file_size}\0{info.CRC}\0".encode())
        try:
            stat = source.stat()
            digest.update(f"{stat.st_size}\0{stat.st_mtime_ns}".encode())
        except OSError:
            return ""
    else:
        entries = _folder_entries(source)
        if not entries:
            return ""
        for child in entries:
            try:
                stat = child.stat()
            except OSError:
                continue
            digest.update(f"{child.name}\0{stat.st_size}\0{stat.st_mtime_ns}\0".encode())
    return digest.hexdigest()


# ---------------------------------------------------------------- matching


@dataclass(frozen=True)
class CanvasMatch:
    """`entry` is the one roster student Canvas's name fits; `candidates` are
    several that fit equally (two students both `smithjohn`)."""

    entry: object | None = None
    candidates: tuple = ()
    exact: bool = False  # matched by Canvas user ID, not by name


def _name_keys(name: str) -> set[str]:
    """Every way a roster name could have been squashed by Canvas:
    its words in each order (`Smith, John` and `John Smith` alike)."""
    from itertools import permutations

    from opengrader.core.submissions.name_match import name_tokens

    words = name_tokens(name)
    if not words:
        return set()
    if len(words) > 4:
        return {"".join(words), "".join(words[-1:] + words[:-1])}
    return {"".join(order) for order in permutations(words)}


def match_canvas_student(canvas: CanvasFileName, roster: Sequence) -> CanvasMatch:
    """The roster student Canvas says uploaded this file.

    By Canvas's user ID first, when the roster is a Canvas gradebook export
    (`canvas_user_id` set on its entries); then by the squashed name — all of
    it, else one name being the other plus a middle name. Two students who fit
    equally are never told apart here.
    """
    by_id = [
        entry
        for entry in roster
        if getattr(entry, "canvas_user_id", "") and entry.canvas_user_id == canvas.user_id
    ]
    if len(by_id) == 1:
        return CanvasMatch(entry=by_id[0], exact=True)
    if not canvas.name_key:
        return CanvasMatch()

    whole = [entry for entry in roster if canvas.name_key in _name_keys(entry.name)]
    if len(whole) == 1:
        return CanvasMatch(entry=whole[0])
    if len(whole) > 1:
        return CanvasMatch(candidates=tuple(whole))

    def _extends(entry) -> bool:  # noqa: ANN001 - any roster entry
        return any(
            min(len(key), len(canvas.name_key)) >= 4
            and (key.startswith(canvas.name_key) or canvas.name_key.startswith(key))
            for key in _name_keys(entry.name)
        )

    partial = [entry for entry in roster if _extends(entry)]
    if len(partial) == 1:
        return CanvasMatch(entry=partial[0])
    return CanvasMatch(candidates=tuple(partial))


def canvas_user_ids(roster_path: str | Path) -> dict[str, str]:
    """Student ID → Canvas user ID, from a Canvas gradebook export (its `ID`
    and `SIS User ID` columns). Empty for any other roster."""
    path = Path(roster_path)
    if path.suffix.lower() != ".csv":
        return {}
    try:
        text = path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError):
        return {}
    reader = csv.reader(io.StringIO(text, newline=""))
    try:
        headings = [" ".join(cell.split()).casefold() for cell in next(reader)]
    except (StopIteration, csv.Error):
        return {}
    if "id" not in headings or "sis user id" not in headings:
        return {}
    id_at, sid_at = headings.index("id"), headings.index("sis user id")
    found: dict[str, str] = {}
    try:
        for row in reader:
            if len(row) <= max(id_at, sid_at):
                continue
            user, sid = row[id_at].strip(), row[sid_at].strip()
            if user.isdigit() and sid:
                found[sid] = user
    except csv.Error:
        return found
    return found


# ---------------------------------------------------------------- import


@dataclass(frozen=True)
class SkippedUpload:
    filename: str
    reason: str


@dataclass(frozen=True)
class CanvasStudentPdf:
    canvas: CanvasFileName
    output_pdf: Path
    uploads: tuple[str, ...]  # the files it was made from, in page order
    photos: int = 0


@dataclass(frozen=True)
class CanvasImportReport:
    source: Path
    output_dir: Path
    students: tuple[CanvasStudentPdf, ...] = ()
    skipped: tuple[SkippedUpload, ...] = ()
    removed: tuple[str, ...] = ()  # PDFs a previous import wrote, now gone from Canvas
    reused: int = 0  # students whose uploads had not changed since the last import

    @property
    def joined(self) -> tuple[CanvasStudentPdf, ...]:
        return tuple(item for item in self.students if len(item.uploads) > 1)

    @property
    def late(self) -> tuple[CanvasStudentPdf, ...]:
        return tuple(item for item in self.students if item.canvas.late)

    def summary(self) -> str:
        """One plain sentence or two for a teacher."""
        parts = [f"{len(self.students)} student PDF(s) from the Canvas download"]
        if self.joined:
            parts.append(f"{len(self.joined)} joined from several uploads")
        photos = sum(item.photos for item in self.students)
        if photos:
            parts.append(f"{photos} photo(s) straightened")
        if self.late:
            parts.append(f"{len(self.late)} marked late by Canvas")
        text = "; ".join(parts) + "."
        if self.skipped:
            text += (
                f" {len(self.skipped)} file(s) could not be used (see the list); "
                "ask those students for a PDF or photos of their work."
            )
        return text


@dataclass
class _Upload:
    canvas: CanvasFileName
    filename: str
    size: int
    signature: str
    read: Callable[[], bytes] = field(repr=False)


def _uploads(source: Path) -> tuple[list[_Upload], list[SkippedUpload]]:
    uploads: list[_Upload] = []
    skipped: list[SkippedUpload] = []
    if source.is_file():
        if source.suffix.lower() != ".zip":
            raise CanvasImportError(f"{source.name} is not a zip file")
        entries = _zip_entries(source)
        if not entries and not zipfile.is_zipfile(source):
            raise CanvasImportError(f"{source.name} could not be opened as a zip file")
        total = 0
        for info in entries:
            filename = info.filename.rsplit("/", 1)[-1]
            canvas = parse_canvas_filename(filename)
            if canvas is None:
                skipped.append(SkippedUpload(filename, "not named by Canvas, so its student is unknown"))
                continue
            if info.file_size > _MAX_MEMBER_BYTES:
                skipped.append(SkippedUpload(filename, "larger than 300 MB"))
                continue
            total += info.file_size
            if total > _MAX_TOTAL_BYTES:
                raise CanvasImportError(f"{source.name} unpacks to more than 4 GB")

            def _read(member: str = info.filename) -> bytes:
                with zipfile.ZipFile(source) as archive:
                    return archive.read(member)

            uploads.append(
                _Upload(canvas, filename, info.file_size, f"{info.file_size}:{info.CRC}", _read)
            )
    elif source.is_dir():
        for child in _folder_entries(source):
            canvas = parse_canvas_filename(child.name)
            if canvas is None:
                skipped.append(SkippedUpload(child.name, "not named by Canvas, so its student is unknown"))
                continue
            stat = child.stat()
            uploads.append(
                _Upload(
                    canvas,
                    child.name,
                    stat.st_size,
                    f"{stat.st_size}:{stat.st_mtime_ns}",
                    child.read_bytes,
                )
            )
    else:
        raise CanvasImportError(f"{source} was not found")
    return uploads, skipped


def _natural_key(text: str) -> tuple:
    return tuple(
        (0, int(part)) if part.isdigit() else (1, part.casefold())
        for part in re.split(r"(\d+)", text)
        if part
    )


def _skip_reason(filename: str) -> str | None:
    suffix = Path(filename).suffix.lower()
    if suffix in PDF_SUFFIXES or suffix in IMAGE_SUFFIXES:
        return None
    kind = _SKIP_REASONS.get(suffix, f"a {suffix or 'file without an extension'} file")
    return f"{kind}, which has no pages to grade"


def _read_state(output_dir: Path) -> dict:
    try:
        data = json.loads((output_dir / _STATE_DIRNAME / CANVAS_IMPORT_FILENAME).read_text())
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _write_state(output_dir: Path, state: dict) -> None:
    directory = output_dir / _STATE_DIRNAME
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / CANVAS_IMPORT_FILENAME
    temporary = target.with_suffix(".tmp")
    temporary.write_text(json.dumps(state, indent=2, sort_keys=True))
    temporary.replace(target)


def _photo_pdf(data: bytes, filename: str, scratch: Path) -> bytes:
    from opengrader.core.submissions.photo_intake import (
        DEFAULT_OUTPUT_DPI,
        load_oriented_image,
        rectify_image,
        write_pdf,
    )

    image_path = scratch / f"photo{Path(filename).suffix.lower()}"
    image_path.write_bytes(data)
    rectified, _method, _note = rectify_image(load_oriented_image(image_path))
    pdf_path = scratch / "photo.pdf"
    write_pdf([rectified], pdf_path, dpi=DEFAULT_OUTPUT_DPI)
    return pdf_path.read_bytes()


def _student_pdf(uploads: Sequence[_Upload], scratch: Path) -> tuple[bytes, int, list[SkippedUpload]]:
    """One PDF of every page these uploads hold, the photos straightened."""
    import fitz

    if len(uploads) == 1 and Path(uploads[0].filename).suffix.lower() in PDF_SUFFIXES:
        data = uploads[0].read()
        try:
            with fitz.open(stream=data, filetype="pdf") as check:
                if check.needs_pass:
                    return b"", 0, [SkippedUpload(uploads[0].filename, "password-protected")]
                if check.page_count == 0:
                    return b"", 0, [SkippedUpload(uploads[0].filename, "a PDF with no pages")]
        except (RuntimeError, ValueError) as exc:
            return b"", 0, [SkippedUpload(uploads[0].filename, f"a PDF that could not be opened ({exc})")]
        return data, 0, []  # kept byte for byte: re-imports change nothing

    photos = 0
    problems: list[SkippedUpload] = []
    joined = fitz.open()
    try:
        for upload in uploads:
            suffix = Path(upload.filename).suffix.lower()
            try:
                data = upload.read()
                if suffix in IMAGE_SUFFIXES:
                    data = _photo_pdf(data, upload.filename, scratch)
                    photos += 1
                with fitz.open(stream=data, filetype="pdf") as part:
                    if part.needs_pass:
                        problems.append(SkippedUpload(upload.filename, "password-protected"))
                        continue
                    joined.insert_pdf(part)
            except Exception as exc:  # noqa: BLE001 - one bad upload never stops the class
                problems.append(SkippedUpload(upload.filename, f"could not be read ({exc})"))
        if joined.page_count == 0:
            return b"", photos, problems
        return joined.tobytes(garbage=3, deflate=True), photos, problems
    finally:
        joined.close()


def _signature(uploads: Iterable[_Upload]) -> str:
    return hashlib.sha256(
        "\n".join(f"{item.filename}\0{item.signature}" for item in uploads).encode()
    ).hexdigest()


def import_canvas_download(
    source: str | Path,
    output_dir: str | Path,
    *,
    progress_callback: Callable[[str], None] | None = None,
) -> CanvasImportReport:
    """Write one PDF per student in `source` (a Canvas zip or its folder) to
    `output_dir`. A student whose uploads are unchanged since the last import
    keeps the PDF already there; one no longer in the download loses the PDF
    this module wrote for them (and nothing else is ever deleted)."""
    source = Path(source)
    output_dir = Path(output_dir)
    emit = progress_callback or (lambda _message: None)

    uploads, skipped = _uploads(source)
    by_student: dict[str, list[_Upload]] = {}
    for upload in uploads:
        reason = _skip_reason(upload.filename)
        if reason is not None:
            skipped.append(SkippedUpload(upload.filename, reason))
            continue
        by_student.setdefault(upload.canvas.user_id, []).append(upload)
    if not by_student:
        raise CanvasImportError(
            f"no PDF or photo uploads found in {source.name}"
            + (f" ({len(skipped)} file(s) skipped)" if skipped else "")
        )

    output_dir.mkdir(parents=True, exist_ok=True)
    previous = _read_state(output_dir).get("students", {})
    state: dict[str, dict] = {}
    students: list[CanvasStudentPdf] = []
    reused = 0

    with tempfile.TemporaryDirectory(prefix="opengrader-canvas-") as scratch_name:
        scratch = Path(scratch_name)
        for position, (user_id, files) in enumerate(sorted(by_student.items()), start=1):
            files.sort(key=lambda item: _natural_key(item.canvas.original or item.filename))
            # Canvas gives a student's files one submission; the newest wins if not.
            canvas = max((item.canvas for item in files), key=lambda c: int(c.submission_id))
            canvas = CanvasFileName(
                name_key=canvas.name_key,
                user_id=canvas.user_id,
                submission_id=canvas.submission_id,
                late=any(item.canvas.late for item in files),
            )
            target = output_dir / f"{canvas.stem}.pdf"
            signature = _signature(files)
            names = tuple(item.filename for item in files)
            before = previous.get(user_id, {})
            if before.get("signature") == signature and target.exists():
                reused += 1
                state[user_id] = before
                students.append(
                    CanvasStudentPdf(canvas, target, names, photos=int(before.get("photos", 0)))
                )
                continue

            emit(f"Preparing {canvas.stem} ({position}/{len(by_student)})…")
            data, photos, problems = _student_pdf(files, scratch)
            skipped.extend(problems)
            if not data:
                continue
            temporary = target.with_suffix(".pdf.tmp")
            temporary.write_bytes(data)
            temporary.replace(target)
            state[user_id] = {"pdf": target.name, "signature": signature, "photos": photos}
            students.append(CanvasStudentPdf(canvas, target, names, photos=photos))

    # A student's PDF this module wrote earlier, under a name no longer made
    # (they left the course, or Canvas gave them a new submission number).
    written = {item["pdf"] for item in state.values()}
    removed: list[str] = []
    for item in previous.values():
        name = item.get("pdf") if isinstance(item, dict) else None
        if name and name not in written and "/" not in name and name.endswith(".pdf"):
            stale = output_dir / name
            if stale.is_file():
                stale.unlink()
                removed.append(name)

    _write_state(output_dir, {"source": str(source), "students": state})
    return CanvasImportReport(
        source=source,
        output_dir=output_dir,
        students=tuple(students),
        skipped=tuple(skipped),
        removed=tuple(removed),
        reused=reused,
    )
