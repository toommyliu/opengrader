"""Painting a student's name, ID and QR code out of a whole page image.

The layout jobs (where each paper starts, where an answer was cut) show the
teacher's AI assistant whole scanned pages, and a whole page is where a
student's identity lives: the Name/ID fields at the top, the QR code
Opengrader printed in a corner (its payload, `OG1;id=…`, *is* the student
ID), and anything the student wrote elsewhere — a name signed beside an
answer, an ID in the margin. Each page goes through these layers, all on the
full-resolution image, before it may leave the class folder:

1. the labelled Name/ID header fields (`identity_redaction`, the same
   plan the grading app's anonymous view uses, its bands grown upward);
   and around every printed Name / Student ID / SID label anywhere on the
   page, from a few label heights above it to the page's right edge —
   students write on the rule above a label as often as on its line;
2. every QR code that can be found, with a margin, and the whole corner
   square Opengrader prints its code in when a code is seen there;
3. every word Tesseract reads that matches a roster name part or ID;
4. every long number, roster or not — student IDs are long numbers;
5. a second read of the painted page: if a name, an ID, a long number, a
   Name/ID label or a readable QR code is still found, the page is
   **withheld**.

Layers 3 and 4 read the page its own way up, decided once per page: the
caller's word, else Tesseract's orientation check, else a clear winner
among reads every way. A sheet fed in the wrong way round has its Name line
at the bottom, upside down, where an upright read sees nothing; reading
every way on every page instead painted printed questions ("(10 pts)" read
upside down came out as the label "(sid"). A page whose way up cannot be
told is read every way, labels by a stricter rule on the turned reads.
Layer 5 reads every way regardless, for names, IDs and long numbers.

What it cannot do: Tesseract reads handwriting badly, so a scrawled name is
missed by layer 3 *and* by the check in layer 5 alike; and a name written
without a label, on a page checked with no roster, cannot be recognised as a
name at all. Layer 5 is why this is still safe enough for its purpose: a
page that is not clearly clean is not sent, and the teacher handles it. A
withheld page costs the teacher a minute; a leaked name cannot be taken
back. For the same reason any error while a page is processed withholds
that page — this module never returns an unpainted image.

Over-painting is cheap here and accepted on purpose: these pages are only
used to judge layout, so a painted word or number loses nothing the
assistant needs. OCR text is never logged or returned.
"""

from __future__ import annotations

import os
import re
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from typing import TYPE_CHECKING, Hashable, Mapping, Sequence, TypeVar

from opengrader.core.pdf_utils import REDACTION_RGB
from opengrader.core.submissions.identity_redaction import (
    IDENTITY_LINE_RE,
    Band,
    clip_bands,
    line_is_identity_field,
    plan_identity_redaction,
)

from .crop_check import (
    _MIN_ID_DIGITS,
    _MIN_NAME_PART,
    _NAME_SIMILARITY,
    _digit_runs,
    find_identity,
    require_tesseract,
)

if TYPE_CHECKING:
    from PIL import Image

__all__ = [
    "Identity",
    "IdentityPaint",
    "PageRedaction",
    "class_identities",
    "describe_check",
    "identity_paint_boxes",
    "redact_crop",
    "redact_page",
    "redact_pages",
    "require_tesseract",
]

Identity = tuple[str, str]  # (name, student id); either may be ""

K = TypeVar("K", bound=Hashable)

# Opengrader prints its QR code in a corner; `pages.catalog._QR_CORNER` says
# how much of the page's width and height that corner square is (a page fed
# in turned puts the code in another corner, so all four count). Kept equal
# to it by a test.
_QR_CORNER = (0.25, 0.2)
# Margin around a detected QR code, as a fraction of its size: the detector's
# corners can sit a module or two inside the code.
_QR_MARGIN = 0.25

# With no roster IDs to go by, a number this long is taken for an ID. Student
# IDs are long numbers; answers rarely are (a year is 4 digits, a phone number
# is not an answer) — and a false hit costs one painted number on a page used
# only to judge layout.
_DEFAULT_LONG_NUMBER = 7

# Tesseract reads small images far better enlarged (as `read_crop_text` does).
_READ_WIDTH = 1200
# Words further apart than this many of their own heights are not one number.
_NUMBER_GAP = 1.5
# How alike a word beside a matched name part must be to another part of the
# same name to be painted with it (see `_name_words`).
_NEIGHBOUR_SIMILARITY = 0.6
# Extra paint around each word box, as a fraction of its height.
_WORD_PAD = 0.2
# A number split into groups ("1234 5678") — how many words at most.
_MAX_NUMBER_WORDS = 4

# The header bands `identity_redaction` plans reach 0.7 of a line above the
# printed field and 1.2 below — enough for a student who writes on the line,
# not for one whose writing sits on a rule a whole line higher (a real scan
# did that). Each band is grown by this fraction of its own height upward
# (about 1.8 more line heights for a one-line band) and downward.
_HEADER_GROW_ABOVE = 0.6
_HEADER_GROW_BELOW = 0.15
# Around every printed Name / Student ID / SID / Signature / Email label on
# the page: this many label heights above it and below it, from the label's
# left edge to the right edge of the page, where the answer to it is written.
_LABEL_ABOVE = 3.0
_LABEL_BELOW = 1.0
# A label's height is taken as at least this fraction of the page's height,
# so a label read as a squashed box still gets a sensible area.
_MIN_LABEL_HEIGHT = 0.006

_NUMERIC_WORD = re.compile(r"[-–]?[0-9A-Za-z|]+[-–]?")


@dataclass(frozen=True)
class PageRedaction:
    image: "Image.Image | None"  # the redacted, downscaled image; None = withheld
    painted: int  # how many areas were painted out
    withheld_reason: str = ""  # plain words, for the teacher, when image is None
    layers: tuple[str, ...] = ()  # which layers painted: "header", "label", "qr", "name", "id", "long-number"


@dataclass(frozen=True)
class _Word:
    text: str
    box: tuple[int, int, int, int]  # x0, y0, x1, y1 on the original image
    line: tuple[int, int, int, int]  # (psm, block, paragraph, line)
    conf: float = -1.0  # Tesseract's confidence in the word, 0-100 (-1: unknown)


@dataclass
class _Paint:
    boxes: list[tuple[int, int, int, int]] = field(default_factory=list)
    layers: list[str] = field(default_factory=list)
    box_layers: list[str] = field(default_factory=list)  # the layer of each box

    def add(self, layer: str, box: tuple[int, int, int, int]) -> None:
        if box not in self.boxes:
            self.boxes.append(box)
            self.box_layers.append(layer)
        if layer not in self.layers:
            self.layers.append(layer)


def describe_check(identities_count: int) -> str:
    """One plain sentence on what each page was searched for."""
    base = "labelled Name/ID fields, QR codes and long numbers were hidden"
    if identities_count <= 0:
        return f"No roster: only {base}."
    noun = "student" if identities_count == 1 else "students"
    return (
        f"Checked against the names and IDs of {identities_count} {noun}; "
        f"{base} as well."
    )


def class_identities(*folders: "str | os.PathLike[str]") -> list[Identity]:
    """Every student any roster file of these folders names, as
    (name, student id) pairs, without repeats.

    Elsewhere two roster files in one folder are no answer (which one is the
    class?); here they are both read, because a name left out of the search
    is a name left on the page. Read: the rosters the pipeline card saved
    (section rosters and the single roster, whether in use or not), and every
    file in the folder that looks like a roster (`.csv` with roster headings,
    `.tsv`/`.txt` of tab-separated rows). A file that cannot be read is
    skipped.
    """
    from pathlib import Path

    from opengrader.core.class_folder import _is_roster_file, _visible_children
    from opengrader.core.pipeline_settings import load_folder_settings
    from opengrader.core.roster import load_roster_students, parse_roster_arg
    from opengrader.core.submissions.roster_check import class_roster_paths

    paths: list[Path] = []
    for raw in folders:
        folder = Path(raw).expanduser()
        if not folder.is_dir():
            continue
        try:
            paths.extend(class_roster_paths(folder))
        except Exception:  # noqa: BLE001 - the files below are still read
            pass
        try:
            saved = load_folder_settings(folder)
        except Exception:  # noqa: BLE001
            saved = None
        entries = [*(saved.section_rosters or []), *([saved.roster] if saved.roster else [])] if saved else []
        for entry in entries:
            try:
                path = Path(parse_roster_arg(str(entry))[0])
            except Exception:  # noqa: BLE001
                continue
            path = path if path.is_absolute() else folder / path
            if path.is_file():
                paths.append(path)
        try:
            paths.extend(p for p in _visible_children(folder) if p.is_file() and _is_roster_file(p))
        except OSError:
            pass

    identities: dict[Identity, None] = {}
    for path in dict.fromkeys(p.resolve() for p in paths):
        try:
            students = load_roster_students(path, allow_missing_id=True)
        except (OSError, UnicodeDecodeError, ValueError):
            continue
        for student in students:
            identity = (" ".join(student.name.split()), student.student_id.strip())
            if any(identity):
                identities[identity] = None
    return list(identities)


def redact_page(
    image: "Image.Image",
    *,
    identities: Sequence[Identity] = (),
    protect: Sequence[Band] = (),
    max_side: int | None = None,
    long_number_digits: int | None = None,
    orientation: int | None = None,
) -> PageRedaction:
    """The page with every identity it can find painted out, or withheld.
    orientation: the page's way up when the caller knows it (degrees
    counter-clockwise that turn the image upright); see `identity_paint_boxes`."""
    try:
        return _redact(
            image,
            identities=identities,
            protect=protect,
            max_side=max_side,
            long_number_digits=long_number_digits,
            orientation=orientation,
        )
    except Exception as exc:  # noqa: BLE001 - an unchecked page never leaves
        # Only the error's kind: its message could quote what was read.
        return PageRedaction(
            image=None,
            painted=0,
            withheld_reason=f"the page could not be checked ({exc.__class__.__name__})",
        )


def redact_pages(
    images: Sequence[tuple[K, "Image.Image", Sequence[Identity]]],
    *,
    jobs: int | None = None,
    max_side: int | None = None,
    long_number_digits: int | None = None,
    orientations: "Mapping[K, int] | None" = None,
) -> dict[K, PageRedaction]:
    """images: (key, image, identities). Parallel, as `crop_check.scan_crops`:
    each Tesseract read is its own process, so threads suffice.
    orientations: key -> the page's way up, for pages whose way up the
    caller already knows (see `redact_page`)."""
    known = dict(orientations or {})

    def one(item: tuple[K, "Image.Image", Sequence[Identity]]) -> tuple[K, PageRedaction]:
        key, image, identities = item
        return key, redact_page(
            image,
            identities=identities,
            max_side=max_side,
            long_number_digits=long_number_digits,
            orientation=known.get(key),
        )

    items = list(images)
    if not items:
        return {}
    workers = jobs or min(8, os.cpu_count() or 2)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        return dict(pool.map(one, items))


# -- the layers ---------------------------------------------------------------


def _redact(
    image: "Image.Image",
    *,
    identities: Sequence[Identity],
    protect: Sequence[Band],
    max_side: int | None,
    long_number_digits: int | None,
    orientation: int | None = None,
) -> PageRedaction:
    from PIL import Image

    page = image.convert("RGB")  # always a copy: the caller's image is untouched
    identities = [(name or "", student_id or "") for name, student_id in identities]
    long_digits = long_number_digits or _long_number_length(identities)
    found, first_reads = _identity_paint(
        page,
        protect=protect,
        identities=identities,
        long_number_digits=long_digits,
        orientation=orientation,
    )
    if not found.available:
        return _withheld(found.reason or "the Name/ID fields could not be found")
    _paint(page, found.boxes)

    # 5. Read the painted page again, every way up — a misjudged way up
    # must not let a name through. Labels count only on a read the page was
    # painted by: read turned from its decided way up, print is garbage
    # that can look like a label, and a label there means nothing.
    for angle in _orientations(page.size):
        if found.orientation is None:
            labels: bool | str = "strict" if angle != 0 else True
        elif angle == found.orientation:
            labels = "strict" if angle != 0 else True
        else:
            labels = False
        # Nothing painted: the page is the one already read that way, so
        # that read is used again instead of running Tesseract twice.
        reuse = first_reads.get(angle) if not found.boxes else None
        problem = _still_identifying(
            _turn(page, angle), identities, long_digits, labels=labels, words=reuse
        )
        if problem:
            return _withheld(problem)
    _boxes, decoded = _qr_detections(page)
    if decoded:
        return _withheld("a QR code could still be read after redaction")

    # 6. Downscale last: painting and checking used every pixel there was.
    if max_side and max(page.size) > max_side:
        page.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
    return PageRedaction(image=page, painted=len(found.boxes), layers=found.layers)


@dataclass(frozen=True)
class IdentityPaint:
    """What to paint on one page: boxes in the page's pixels (x0, y0, x1, y1)."""

    boxes: tuple[tuple[int, int, int, int], ...] = ()
    layers: tuple[str, ...] = ()  # as `PageRedaction.layers`
    available: bool = True  # False: the page could not be read, so show nothing
    reason: str = ""  # why not available, or a note (e.g. "header too faint …")
    # The layer of each box in `boxes`, in the same order ("header", "label",
    # "qr", …): a caller that uses only some boxes (an answer crop takes the
    # ones it overlaps) can say which kind it painted.
    box_layers: tuple[str, ...] = ()
    # The page's way up as decided (degrees counter-clockwise `_turn` turns
    # it to read it upright), or None when it could not be told and every
    # way was read; and how it was decided ("given", "osd", "reads",
    # "unclear").
    orientation: int | None = 0
    orientation_by: str = ""

    def bands(self, size: tuple[int, int]) -> tuple[Band, ...]:
        """The boxes as normalized (x, y, w, h), as `draw_page_overlays` takes them."""
        width, height = size
        return tuple(
            (x0 / width, y0 / height, (x1 - x0) / width, (y1 - y0) / height)
            for x0, y0, x1, y1 in self.boxes
        )


def identity_paint_boxes(
    image: "Image.Image",
    *,
    protect: Sequence[Band] = (),
    identities: Sequence[Identity] = (),
    long_number_digits: int | None = None,
    orientation: int | None = None,
) -> IdentityPaint:
    """Where a page shows who wrote it — layers 1 to 4, without the second
    read. Shared by `redact_page` and the grading app's anonymous page view.

    With no `identities` and no `long_number_digits` it needs no roster: the
    labelled header fields (bands grown upward), the area by every Name/ID
    label on the page read every way up, and QR codes. `identities` adds
    their names and IDs wherever they are written; `long_number_digits`
    paints every number that long.

    Nothing is painted inside `protect` (normalized x, y, w, h — the answer
    being graded): a box reaching into it is cut short at its edge, as
    `identity_redaction.clip_bands` cuts the header bands.

    The words are read once, the page's own way up (`_page_reads`):
    `orientation` when the caller knows it (degrees counter-clockwise that
    turn the image upright: 0, 90, 180 or 270), else as Tesseract's
    orientation check or a comparison of reads decides; only when that
    cannot be told is every way read, as a sheet fed in upside down must
    not slip through.
    """
    return _identity_paint(
        image,
        protect=protect,
        identities=identities,
        long_number_digits=long_number_digits,
        orientation=orientation,
    )[0]


def _identity_paint(
    image: "Image.Image",
    *,
    protect: Sequence[Band],
    identities: Sequence[Identity],
    long_number_digits: int | None,
    orientation: int | None,
) -> tuple[IdentityPaint, dict[int, list[_Word]]]:
    """`identity_paint_boxes`, and the reads it made ({angle: words}), so a
    caller can reuse a read of a page it then leaves unpainted."""
    page = image if image.mode == "RGB" else image.convert("RGB")
    width, height = page.size
    identities = [(name or "", student_id or "") for name, student_id in identities]
    paint = _Paint()
    reads: dict[int, list[_Word]] = {}

    # 1. The labelled header fields.
    plan = plan_identity_redaction(page, protect=protect)
    if not plan.available:
        return IdentityPaint(available=False, reason=plan.reason or "the Name/ID fields could not be found"), reads
    grown = [
        (x, y - h * _HEADER_GROW_ABOVE, w, h * (1 + _HEADER_GROW_ABOVE + _HEADER_GROW_BELOW))
        for x, y, w, h in plan.bands
    ]
    for x, y, w, h in clip_bands(grown, protect):
        paint.add("header", _clamp((x * width, y * height, (x + w) * width, (y + h) * height), page.size))

    # 2. QR codes.
    for box in _qr_paint_boxes(page):
        paint.add("qr", box)

    # 3 and 4. Words, read the page's own way up (a sheet fed in upside
    # down shows its Name line at the bottom, upside down, which an upright
    # read does not see): labels, names and IDs, long numbers.
    reads, decided, how = _page_reads(page, orientation)
    for angle, words in reads.items():
        size = _turn_size(page.size, angle)
        # 1b. The area around every Name/ID label, wherever on the page it
        # is and whether or not the header plan found its line. Strict on a
        # read turned from the way the page was printed.
        for box in _label_paint_boxes(words, size, strict=angle != 0):
            paint.add("label", _unturn(box, angle, page.size))
        for layer, box in _word_paint_boxes(words, identities, long_number_digits):
            paint.add(layer, _unturn(box, angle, page.size))

    protected = [_clamp((x * width, y * height, (x + w) * width, (y + h) * height), page.size) for x, y, w, h in protect]
    boxes: list[tuple[int, int, int, int]] = []
    layers: list[str] = []
    box_layers: list[str] = []
    for box, layer in zip(paint.boxes, paint.box_layers):
        clipped = _clip_to_protect(box, protected)
        if clipped is not None and clipped not in boxes:
            boxes.append(clipped)
            box_layers.append(layer)
            if layer not in layers:
                layers.append(layer)
    return IdentityPaint(
        boxes=tuple(boxes),
        layers=tuple(layers),
        reason=plan.reason,
        box_layers=tuple(box_layers),
        orientation=decided,
        orientation_by=how,
    ), reads


def _clip_to_protect(
    box: tuple[int, int, int, int], protected: Sequence[tuple[int, int, int, int]]
) -> tuple[int, int, int, int] | None:
    """The box with any part over a protected area cut away from above or
    below (whichever leaves more), or None when nothing is left. Only areas
    it overlaps side to side count, so a box beside the answer is kept."""
    x0, y0, x1, y1 = box
    for px0, py0, px1, py1 in protected:
        if px1 <= x0 or px0 >= x1 or py1 <= y0 or py0 >= y1:
            continue  # no overlap
        above = (y0, min(y1, py0))  # the part above the protected area
        below = (max(y0, py1), y1)  # the part below it
        y0, y1 = max((above, below), key=lambda span: span[1] - span[0])
        if y1 <= y0:
            return None
    return (x0, y0, x1, y1)


# Tesseract's orientation check (OSD) is believed from this confidence up.
# On the cs101 sample scan its answers were all right, at 3.1 to 11 for
# written pages; a page with little print (a scratch sheet) makes it fail,
# and then the reads are compared instead.
_OSD_MIN_CONF = 2.0
# Comparing reads: a way up wins when its read has at least this many
# confident, word-like words, and this many times as many as any other way.
_READ_MIN_WORDS = 6
_READ_MARGIN = 2.0
_WORD_CONF = 70.0


def _page_reads(
    page: "Image.Image", orientation: int | None
) -> tuple[dict[int, list[_Word]], int | None, str]:
    """The page's words, read its own way up: {angle: words}, the angle
    decided (None: unclear, every way read) and how it was decided.

    A read turned away from how a page was printed is garbage that can
    contain a label ("(10 pts)" upside down read as "(sid") and paint over
    a question, so a page is read one way when that way can be told — the
    caller's word, else Tesseract's orientation check, else a clear winner
    among reads every way. Only an unclear page keeps every read, so a
    sheet fed in upside down is never read upright only by mistake."""
    if orientation is not None:
        angle = orientation % 360
        if angle not in (0, 90, 180, 270):
            raise ValueError(f"orientation must be 0, 90, 180 or 270 degrees, not {orientation}")
        return {angle: _read_words(_turn(page, angle))}, angle, "given"
    angle = _osd_angle(page)
    if angle is not None:
        return {angle: _read_words(_turn(page, angle))}, angle, "osd"
    reads = {angle: _read_words(_turn(page, angle)) for angle in _orientations(page.size)}
    winner = _clear_winner(reads)
    if winner is not None:
        return {winner: reads[winner]}, winner, "reads"
    return reads, None, "unclear"


def _osd_angle(page: "Image.Image") -> int | None:
    """The turn (degrees counter-clockwise) that puts the page upright, by
    Tesseract's orientation check, or None when it cannot tell surely."""
    import pytesseract
    from PIL import ImageOps

    try:
        found = pytesseract.image_to_osd(ImageOps.grayscale(page), output_type=pytesseract.Output.DICT)
        rotate, confidence = int(found["rotate"]), float(found["orientation_conf"])
    except Exception:  # noqa: BLE001 - too little print, or no osd data installed
        return None
    if confidence < _OSD_MIN_CONF:
        return None
    # OSD says how far the page was turned counter-clockwise; turning it
    # back is the rest of the circle.
    angle = (-rotate) % 360
    # A portrait page said to lie on its side is not believed: it is read
    # upright and upside down, compared, as an unsure answer would be.
    return angle if angle in _orientations(page.size) else None


def _word_score(words: Sequence[_Word]) -> int:
    """Confident, word-like words in a read: print read the right way up
    gives many; read upside down, few."""
    return sum(
        1
        for word in words
        if word.conf >= _WORD_CONF and re.fullmatch(r"[A-Za-z]{3,}", word.text.strip(".,:;?!()\"'"))
    )


def _clear_winner(reads: dict[int, list[_Word]]) -> int | None:
    scores = sorted(((_word_score(words), angle) for angle, words in reads.items()), reverse=True)
    if not scores:
        return None
    best, angle = scores[0]
    second = scores[1][0] if len(scores) > 1 else 0
    if best >= _READ_MIN_WORDS and best >= _READ_MARGIN * second:
        return angle
    return None


def _turn_size(size: tuple[int, int], angle: int) -> tuple[int, int]:
    width, height = size
    return (height, width) if angle in (90, 270) else (width, height)


def _orientations(size: tuple[int, int]) -> tuple[int, ...]:
    """The turns (degrees, counter-clockwise) a page is read at. Upside down
    is common (a sheet fed in the wrong way round); a portrait sheet on its
    side renders wider than tall, so only such a page is read sideways too."""
    width, height = size
    return (0, 180, 90, 270) if width > height else (0, 180)


def _turn(page: "Image.Image", angle: int) -> "Image.Image":
    return page if angle == 0 else page.rotate(angle, expand=True)


def _unturn(box: tuple[int, int, int, int], angle: int, size: tuple[int, int]) -> tuple[int, int, int, int]:
    """A box on the page turned by `angle` (as `_turn` turns it), on the page
    as it is."""
    width, height = size
    u0, v0, u1, v1 = box
    if angle == 180:
        mapped = (width - u1, height - v1, width - u0, height - v0)
    elif angle == 90:  # turned left: the page's right edge is now its top
        mapped = (width - v1, u0, width - v0, u1)
    elif angle == 270:
        mapped = (v0, height - u1, v1, height - u0)
    else:
        mapped = (u0, v0, u1, v1)
    return _clamp(mapped, size)


def _withheld(reason: str) -> PageRedaction:
    return PageRedaction(image=None, painted=0, withheld_reason=reason)


def _long_number_length(identities: Sequence[Identity]) -> int:
    lengths = [
        len(digits)
        for _name, student_id in identities
        if len(digits := re.sub(r"\D", "", student_id)) >= _MIN_ID_DIGITS
    ]
    return min(lengths) if lengths else _DEFAULT_LONG_NUMBER


def _clamp(box: Sequence[float], size: tuple[int, int]) -> tuple[int, int, int, int]:
    width, height = size
    x0, y0, x1, y1 = box
    return (
        max(0, int(x0)),
        max(0, int(y0)),
        min(width, int(round(x1))),
        min(height, int(round(y1))),
    )


def _paint(page: "Image.Image", boxes: Sequence[tuple[int, int, int, int]]) -> None:
    from PIL import ImageDraw

    pen = ImageDraw.Draw(page)
    for x0, y0, x1, y1 in boxes:
        if x1 > x0 and y1 > y0:
            pen.rectangle([x0, y0, x1 - 1, y1 - 1], fill=REDACTION_RGB)


# -- QR codes -------------------------------------------------------------------


def _qr_detections(page: "Image.Image") -> tuple[list[tuple[float, float, float, float]], bool]:
    """Bounding boxes of every QR code found, and whether any decoded.

    Detection is scale sensitive, so the page is tried at full size and
    halved, and each corner square on its own (as `catalog.corner_code` reads
    them — a code alone in a crop is found more often than on a busy page).
    """
    import cv2
    import numpy as np

    gray_full = np.array(page.convert("L"))
    width, height = page.size
    regions = [(0, 0, width, height)] + list(_corner_squares(page.size))
    detector = cv2.QRCodeDetector()
    boxes: list[tuple[float, float, float, float]] = []
    decoded_any = False
    for rx0, ry0, rx1, ry1 in regions:
        gray = gray_full[ry0:ry1, rx0:rx1]
        if gray.size == 0:
            continue
        for scale in (1.0, 0.5):
            img = gray if scale == 1.0 else cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
            found: list = []
            try:
                ok, texts, points, _straight = detector.detectAndDecodeMulti(img)
                if ok and points is not None:
                    found.extend(points)
                    decoded_any = decoded_any or any(texts)
            except cv2.error:
                pass
            try:
                ok, points = detector.detectMulti(img)
                if ok and points is not None:
                    found.extend(points)
            except cv2.error:
                pass
            for quad in found:
                xs = [float(p[0]) / scale + rx0 for p in quad]
                ys = [float(p[1]) / scale + ry0 for p in quad]
                boxes.append((min(xs), min(ys), max(xs), max(ys)))
    return boxes, decoded_any


def _corner_squares(size: tuple[int, int]) -> list[tuple[int, int, int, int]]:
    width, height = size
    w, h = round(width * _QR_CORNER[0]), round(height * _QR_CORNER[1])
    return [
        (width - w, 0, width, h),
        (0, 0, w, h),
        (0, height - h, w, height),
        (width - w, height - h, width, height),
    ]


def _qr_paint_boxes(page: "Image.Image") -> list[tuple[int, int, int, int]]:
    boxes, _decoded = _qr_detections(page)
    paint: list[tuple[int, int, int, int]] = []
    corners = _corner_squares(page.size)
    for x0, y0, x1, y1 in boxes:
        side = max(x1 - x0, y1 - y0)
        margin = side * _QR_MARGIN + 4
        paint.append(_clamp((x0 - margin, y0 - margin, x1 + margin, y1 + margin), page.size))
        # A code seen in a corner square is painted with the whole square:
        # the detector's box can cover only part of a code, and the rest
        # would still carry the ID. That is where Opengrader prints its code,
        # so little else is lost there; a code elsewhere gets the margin only.
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        for corner in corners:
            if corner[0] <= cx < corner[2] and corner[1] <= cy < corner[3] and corner not in paint:
                paint.append(corner)
    return paint


# -- words: names, IDs, long numbers -------------------------------------------


def _read_words(page: "Image.Image") -> list[_Word]:
    """Every word Tesseract reads, with its box on the original page; read
    twice (sparse words, and as a block), as `read_crop_text` reads crops."""
    import pytesseract
    from PIL import ImageOps
    from pytesseract import Output

    gray = ImageOps.grayscale(page)
    scale = 1
    if gray.width < _READ_WIDTH:
        scale = max(1, _READ_WIDTH // max(gray.width, 1))
        gray = gray.resize((gray.width * scale, gray.height * scale))
    words: list[_Word] = []
    for psm in (11, 6):
        data = pytesseract.image_to_data(gray, config=f"--psm {psm}", output_type=Output.DICT)
        for index, raw in enumerate(data["text"]):
            text = (raw or "").strip()
            if not text:
                continue
            left, top = int(data["left"][index]), int(data["top"][index])
            w, h = int(data["width"][index]), int(data["height"][index])
            words.append(
                _Word(
                    text=text,
                    # Back from the enlarged copy to the page's own pixels.
                    box=(left // scale, top // scale, -(-(left + w) // scale), -(-(top + h) // scale)),
                    line=(psm, int(data["block_num"][index]), int(data["par_num"][index]), int(data["line_num"][index])),
                    conf=_conf(data["conf"][index]),
                )
            )
    return words


def _conf(value: object) -> float:
    try:
        return float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return -1.0


def _lines(words: Sequence[_Word]) -> list[list[_Word]]:
    grouped: dict[tuple[int, int, int, int], list[_Word]] = {}
    for word in words:
        grouped.setdefault(word.line, []).append(word)
    return [sorted(line, key=lambda w: w.box[0]) for line in grouped.values()]


def _label_paint_boxes(
    words: Sequence[_Word], size: tuple[int, int], *, strict: bool = False
) -> list[tuple[int, int, int, int]]:
    """The area by every printed identity label: "Name", "Student ID", "SID",
    "Signature", "Email" — on a line that looks like a field to fill in
    (`identity_redaction.line_is_identity_field`, the rule the header plan
    uses, so "Name three properties of a stack" in a long question is not
    one). Handwriting answering a label may sit on its line, on a rule above
    it, or run to the page edge; the area covers all three.

    strict: the label must be a word of its own, letters only but for a
    closing ":" or "." — for a read of the page turned from the way it
    was printed, where print comes out as garbage that can contain a label
    glued to other marks ("(10 pts)" upside down read as "(sid")."""
    width, height = size
    boxes: list[tuple[int, int, int, int]] = []
    for line in _lines(words):
        if not line_is_identity_field(" ".join(w.text for w in line)):
            continue
        for word in line:
            if strict:
                cleaned = word.text.rstrip(":.")
                if not re.fullmatch(r"[A-Za-z][A-Za-z-]*", cleaned):
                    continue
            else:
                cleaned = re.sub(r"[^A-Za-z#-]", "", word.text)
            if not cleaned or not IDENTITY_LINE_RE.fullmatch(cleaned):
                continue
            x0, y0, _x1, y1 = word.box
            label_height = max(y1 - y0, height * _MIN_LABEL_HEIGHT)
            pad = label_height * _WORD_PAD
            boxes.append(
                _clamp(
                    (x0 - pad, y0 - label_height * _LABEL_ABOVE, width, y1 + label_height * _LABEL_BELOW),
                    size,
                )
            )
    return boxes


def _name_parts(identities: Sequence[Identity]) -> list[tuple[str, ...]]:
    """Each student's name parts long enough to look for, lower-cased."""
    return [
        parts
        for name, _id in identities
        if (parts := tuple(p.casefold() for p in re.findall(r"[A-Za-z]+", name) if len(p) >= _MIN_NAME_PART))
    ]


def _part_matches(part: str, piece: str, similarity: float = _NAME_SIMILARITY) -> bool:
    # Three-letter parts must match exactly, so "Ann" does not paint "and";
    # longer ones as loosely as crop_check matches them.
    if len(part) <= 3:
        return piece == part
    return SequenceMatcher(None, part, piece).ratio() >= similarity


def _matched_parts(word: str, parts: tuple[str, ...], similarity: float = _NAME_SIMILARITY) -> set[str]:
    pieces = [p.casefold() for p in re.findall(r"[A-Za-z]+", word) if len(p) >= _MIN_NAME_PART]
    return {part for part in parts for piece in pieces if _part_matches(part, piece, similarity)}


def _name_words(line: Sequence[_Word], names: Sequence[tuple[str, ...]]) -> set[int]:
    """Indexes of the words on a line that are part of a student's name.

    A word next to one that matched is painted too when it is loosely like
    another part of the same name: OCR often reads one half of a name well
    and the other badly ("Sane Smith"), and the badly read half would
    otherwise be read correctly on the second pass and withhold the page.
    """
    hits: set[int] = set()
    for parts in names:
        for index, word in enumerate(line):
            matched = _matched_parts(word.text, parts)
            if not matched:
                continue
            hits.add(index)
            others = tuple(part for part in parts if part not in matched)
            for neighbour in (index - 1, index + 1):
                if 0 <= neighbour < len(line) and others:
                    if _matched_parts(line[neighbour].text, others, _NEIGHBOUR_SIMILARITY):
                        hits.add(neighbour)
    return hits


def _is_numeric(word: str) -> bool:
    """A word that is part of a number as `_digit_runs` reads one: mostly
    digits, nothing else around it but a dash."""
    if not _NUMERIC_WORD.fullmatch(word):
        return False
    real = sum(c.isdigit() for c in word)
    return bool(real) and real * 2 >= len(word.strip("-–"))


def _number_groups(line: Sequence[_Word]) -> list[list[_Word]]:
    """Runs of numeric words close together on a line: "1234 5678" is one
    number, "3   5   7" set far apart is three."""
    groups: list[list[_Word]] = []
    current: list[_Word] = []
    for word in line:
        if not _is_numeric(word.text):
            if current:
                groups.append(current)
            current = []
            # A word with digits and other things ("ID:123456789") is its own group.
            if any(c.isdigit() for c in word.text):
                groups.append([word])
            continue
        if current:
            previous = current[-1]
            height = max(1, previous.box[3] - previous.box[1], word.box[3] - word.box[1])
            if word.box[0] - previous.box[2] > height * _NUMBER_GAP:
                groups.append(current)
                current = []
        current.append(word)
    if current:
        groups.append(current)
    return groups


def _id_matches(text: str, ids: Sequence[str]) -> bool:
    return any(find_identity(text, name="", student_id=student_id) for student_id in ids)


def _word_paint_boxes(
    words: Sequence[_Word], identities: Sequence[Identity], long_digits: int | None
) -> list[tuple[str, tuple[int, int, int, int]]]:
    """Name and ID words of these identities; numbers of `long_digits` or
    more digits too, unless it is None."""
    names = _name_parts(identities)
    ids = [student_id for _name, student_id in identities if student_id.strip()]
    found: list[tuple[str, tuple[int, int, int, int]]] = []
    for line in _lines(words):
        for index in sorted(_name_words(line, names)):
            found.append(("name", _padded(line[index].box)))
        for group in _number_groups(line):
            # The smallest stretch of the group that makes an ID, so a long
            # line of numbers loses only the ID; the whole group otherwise.
            matched = False
            if ids:
                for size in range(1, min(len(group), _MAX_NUMBER_WORDS) + 1):
                    for start in range(0, len(group) - size + 1):
                        window = group[start : start + size]
                        if _id_matches(" ".join(w.text for w in window), ids):
                            found.extend(("id", _padded(w.box)) for w in window)
                            matched = True
                    if matched:
                        break
            if matched:
                continue
            digits = max((len(run) for run in _digit_runs(" ".join(w.text for w in group))), default=0)
            if long_digits is not None and digits >= long_digits:
                found.extend(("long-number", _padded(w.box)) for w in group)
    return found


def _padded(box: tuple[int, int, int, int]) -> tuple[int, int, int, int]:
    x0, y0, x1, y1 = box
    pad = max(2, round((y1 - y0) * _WORD_PAD))
    return (max(0, x0 - pad), max(0, y0 - pad), x1 + pad, y1 + pad)


# -- the second read ------------------------------------------------------------


def _still_identifying(
    page: "Image.Image",
    identities: Sequence[Identity],
    long_digits: int,
    *,
    labels: "bool | str" = True,
    words: "Sequence[_Word] | None" = None,
) -> str:
    """Why the painted page may not go, or "" when nothing is found on it.
    labels: look for a Name/ID label too (True), by the strict rule
    ("strict"), or not (False). words: a read of this very image already
    made."""
    words = _read_words(page) if words is None else words
    lines = _lines(words)
    if labels and _label_paint_boxes(words, page.size, strict=labels == "strict"):
        # Every label found the first time sits inside paint now; one read
        # only now was missed then, and what is written by it may show.
        return "a Name or ID field could still be read after redaction"
    # The same text `read_crop_text` would give: one line per line read.
    text = "\n".join(" ".join(w.text for w in line) for line in lines)
    for name, student_id in identities:
        what = find_identity(text, name=name, student_id=student_id)
        if what == "student id":
            return "a student ID could still be read after redaction"
        if what == "name":
            return "the student's name could still be read after redaction"
    for line in lines:
        for group in _number_groups(line):
            runs = _digit_runs(" ".join(w.text for w in group))
            if any(len(run) >= long_digits for run in runs):
                return "a long number, which may be a student ID, could still be read after redaction"
    return ""


# -- answer crops -----------------------------------------------------------------
#
# An answer crop is the opposite job to a layout page: the grading assistant
# must read every stroke of the answer, so painting is precise instead of
# generous. There is no long-number layer (an answer may well be a long
# number), no QR corner square (a crop has no page corners), and a
# classmate's name is painted only when it is written as a name (see
# `_classmate_name_words`). What is painted: areas the caller found on the
# whole page (the Name/ID header, labels — `areas`), a QR code seen in the
# crop, a Name/ID label in the crop, the student's own name and ID, and the
# names and IDs of the class roster.

# A classmate's name part alone counts only when it is at least this long,
# read exactly, and capitalised: "Little" in "Little endian" can still be
# painted for a classmate called Little, but "Max" (from max()) or "grace"
# (a grace period) never are.
_CLASSMATE_SINGLE_PART = 6


def redact_crop(
    image: "Image.Image",
    *,
    own: Identity = ("", ""),
    classmates: Sequence[Identity] = (),
    areas: Sequence[tuple[int, int, int, int]] = (),
    orientation: int | None = None,
) -> PageRedaction:
    """An answer crop with the identities in it painted out, or withheld.

    `own` is the (name, id) of the student who wrote the answer; any match
    `crop_check.find_identity` would make is painted. `classmates` are
    everyone else the class roster names: their IDs are painted as exactly
    as the student's own (one misread digit allowed for six or more), their
    names only as a full name (two parts side by side) or one long part
    read exactly. `areas` are boxes in the crop's pixels to paint whatever
    the crop shows there (the Name/ID header of the page it was cut from).

    The painted crop is read again, upright and upside down; if the
    student's name or ID, a classmate's (by the same rules), a Name/ID label
    or a readable QR code is still found, it is withheld. `withheld_reason`
    is then what it may show, short enough for "may show the student's …":
    "name", "student id", "name or ID field", "QR code", or "unreadable
    image" when the crop could not be checked at all. The caller's image is
    never changed, and the image is not downscaled.

    Name/ID labels are looked for only the crop's own way up: `orientation`
    (0 or 180) when the caller knows it, else the read that is clearly the
    right way up (`_clear_winner`), else upright — a crop with too little
    print to tell is read for labels upright only, as before, because a
    label read in upside-down print would paint the answer under it.
    """
    try:
        return _redact_crop(image, own=own, classmates=classmates, areas=areas, orientation=orientation)
    except Exception:  # noqa: BLE001 - an unchecked crop never leaves
        return _withheld("unreadable image")


def _redact_crop(
    image: "Image.Image",
    *,
    own: Identity,
    classmates: Sequence[Identity],
    areas: Sequence[tuple[int, int, int, int]],
    orientation: int | None = None,
) -> PageRedaction:
    crop = image.convert("RGB")  # a copy: the caller's image is untouched
    own = (own[0] or "", own[1] or "")
    others = _others(own, classmates)
    paint = _Paint()
    for box in areas:
        clamped = _clamp(box, crop.size)
        if clamped[2] > clamped[0] and clamped[3] > clamped[1]:
            paint.add("header", clamped)
    qr_boxes, _decoded = _qr_detections(crop)
    for x0, y0, x1, y1 in qr_boxes:
        margin = max(x1 - x0, y1 - y0) * _QR_MARGIN + 4
        paint.add("qr", _clamp((x0 - margin, y0 - margin, x1 + margin, y1 + margin), crop.size))

    # Upright and upside down only: a crop is cut from a page the splitter
    # already turned the right way up, and a sideways read of a wide crop
    # would double the time for nothing. Upside down catches a name written
    # the wrong way round in a margin, and a page the splitter missed.
    angles = (0, 180)
    first_reads: dict[int, list[_Word]] = {}
    for angle in angles:
        first_reads[angle] = _read_words(_turn(crop, angle))
    # Labels the crop's own way up only. Print read upside down comes out as
    # short garbage, and "(10 pts)" turned read as "(sid" on a real scan: a
    # label match there would paint the answer under it. A name or ID is
    # matched strictly enough to be looked for both ways.
    if orientation is not None and orientation % 360 in angles:
        label_angle = orientation % 360
    else:
        label_angle = _clear_winner(first_reads)
        label_angle = 0 if label_angle is None else label_angle
    for angle in angles:
        words = first_reads[angle]
        size = _turn_size(crop.size, angle)
        if angle == label_angle:
            for box in _label_paint_boxes(words, size, strict=angle != 0):
                paint.add("label", _unturn(box, angle, crop.size))
        for layer, box in _crop_word_boxes(words, own, others):
            paint.add(layer, _unturn(box, angle, crop.size))
    _paint(crop, paint.boxes)

    # The second read. With nothing painted the crop is the one already
    # read, so that read is reused instead of running Tesseract again.
    for angle in angles:
        words = _read_words(_turn(crop, angle)) if paint.boxes else first_reads[angle]
        problem = _crop_still_identifying(
            words, _turn(crop, angle).size, own, others,
            labels=("strict" if angle != 0 else True) if angle == label_angle else False,
        )
        if problem:
            return _withheld(problem)
    if paint.boxes:
        _boxes, decoded = _qr_detections(crop)
    else:
        decoded = _decoded
    if decoded:
        return _withheld("QR code")
    return PageRedaction(image=crop, painted=len(paint.boxes), layers=tuple(paint.layers))


def _others(own: Identity, classmates: Sequence[Identity]) -> list[Identity]:
    """The roster without the student themself (their name is matched by the
    looser own-name rule already)."""
    own_name = " ".join(own[0].split()).casefold()
    own_id = re.sub(r"\D", "", own[1])
    others: list[Identity] = []
    for name, student_id in classmates:
        name, student_id = " ".join((name or "").split()), (student_id or "").strip()
        same_name = bool(own_name) and name.casefold() == own_name
        same_id = bool(own_id) and re.sub(r"\D", "", student_id) == own_id
        if (name or student_id) and not same_name and not same_id:
            others.append((name, student_id))
    return others


def _pieces(word: str) -> list[str]:
    return [p for p in re.findall(r"[A-Za-z]+", word) if len(p) >= _MIN_NAME_PART]


def _own_name_words(lines: Sequence[Sequence[_Word]], name: str) -> list[tuple[int, int]]:
    """(line, word) indexes of the student's own name, by `find_identity`'s
    rule: a part of four letters or more written capitalised counts alone;
    any matching part counts once two different parts are in the crop. A
    lower-case "will" in an answer by a student named Will is left alone —
    and the second read, which uses the same rule, does not object to it."""
    parts = _name_parts([(name, "")])
    if not parts:
        return []
    [own_parts] = parts
    hits: list[tuple[int, int, set[str], bool]] = []
    for li, line in enumerate(lines):
        for wi, word in enumerate(line):
            matched = _matched_parts(word.text, own_parts)
            if matched:
                capital = any(
                    piece[:1].isupper() and _matched_parts(piece, tuple(p for p in matched if len(p) >= 4))
                    for piece in _pieces(word.text)
                )
                hits.append((li, wi, matched, capital))
    distinct = set().union(*(matched for _li, _wi, matched, _cap in hits)) if hits else set()
    chosen = [(li, wi) for li, wi, _m, capital in hits if capital or len(distinct) >= 2]
    # A badly read other half of the name next to a painted part goes too,
    # as on whole pages (`_name_words`): read better the second time, it
    # would withhold the crop.
    extra: list[tuple[int, int]] = []
    for li, wi in chosen:
        line = lines[li]
        for neighbour in (wi - 1, wi + 1):
            if 0 <= neighbour < len(line) and (li, neighbour) not in chosen:
                if _matched_parts(line[neighbour].text, own_parts, _NEIGHBOUR_SIMILARITY):
                    extra.append((li, neighbour))
    return chosen + extra


def _classmate_name_words(lines: Sequence[Sequence[_Word]], classmates: Sequence[Identity]) -> list[tuple[int, int]]:
    """(line, word) indexes of a classmate's name written as a name.

    Painting every word that looks like any part of any classmate's name
    would paint answers: a class of thirty has a Grace, a Max and a Little,
    and "grace period", max() and "little endian" are answers. So a
    classmate's name counts only as two of their name parts side by side on
    one line ("Andy Cortes", "Cortes, Andy"), or one part of six letters or
    more read exactly and capitalised. The cost: a classmate's first name
    alone, or a scrawl Tesseract half reads, stays — the student's own name
    is matched more loosely, and a classmate's name in someone's answer is
    rare.
    """
    names = _name_parts(classmates)
    found: list[tuple[int, int]] = []
    for li, line in enumerate(lines):
        for wi, word in enumerate(line):
            for parts in names:
                matched = _matched_parts(word.text, parts)
                if not matched:
                    continue
                if wi + 1 < len(line):
                    rest = tuple(p for p in parts if p not in matched)
                    if rest and _matched_parts(line[wi + 1].text, rest):
                        found += [(li, wi), (li, wi + 1)]
                        continue
                if any(
                    piece[:1].isupper() and piece.casefold() in parts and len(piece) >= _CLASSMATE_SINGLE_PART
                    for piece in _pieces(word.text)
                ):
                    found.append((li, wi))
    return found


def _crop_word_boxes(
    words: Sequence[_Word], own: Identity, others: Sequence[Identity]
) -> list[tuple[str, tuple[int, int, int, int]]]:
    """Name and ID words to paint on a crop: the student's own, and the
    roster's by the stricter rule. No long-number layer: an answer can be a
    long number, and only a number that is someone's ID is hidden."""
    lines = _lines(words)
    found: list[tuple[str, tuple[int, int, int, int]]] = []
    for li, wi in _own_name_words(lines, own[0]) + _classmate_name_words(lines, others):
        found.append(("name", _padded(lines[li][wi].box)))
    ids = [student_id for _name, student_id in [own, *others] if student_id.strip()]
    if ids:
        for line in lines:
            for group in _number_groups(line):
                for size in range(1, min(len(group), _MAX_NUMBER_WORDS) + 1):
                    windows = [group[s : s + size] for s in range(0, len(group) - size + 1)]
                    hits = [w for w in windows if _id_matches(" ".join(x.text for x in w), ids)]
                    for window in hits:
                        found.extend(("id", _padded(w.box)) for w in window)
                    if hits:
                        break
    return found


def _crop_still_identifying(
    words: Sequence[_Word],
    size: tuple[int, int],
    own: Identity,
    others: Sequence[Identity],
    *,
    labels: "bool | str" = True,
) -> str:
    """What the crop may still show ("" for nothing), by the rules it was
    painted by (labels only on the read they are painted from; "strict" as
    `_label_paint_boxes` takes it)."""
    if labels and _label_paint_boxes(words, size, strict=labels == "strict"):
        return "name or ID field"
    lines = _lines(words)
    text = "\n".join(" ".join(w.text for w in line) for line in lines)
    what = find_identity(text, name=own[0], student_id=own[1])
    if what:
        return what
    for _name, student_id in others:
        if student_id.strip() and find_identity(text, name="", student_id=student_id):
            return "student id"
    if _classmate_name_words(lines, others):
        return "name"
    return ""
