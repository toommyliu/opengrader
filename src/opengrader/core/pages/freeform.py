"""Where the answers are on pages a student wrote from scratch.

A student who uploads their own pages (to Canvas, or as phone photos) did not
answer on a printed assignment: there is nothing to line the page up with,
only the numbers they wrote beside their answers — `1.`, `2)`, `Q3`, `#4`,
`Question 5`, a part's `a)`. This module finds those numbers in the left
margin, keeps the run of them that follows the answer key's questions in
order (a numbered list inside an answer, or a "2" in a sum, does not), and
cuts each answer from its number down to the next one, across pages.

It never guesses silently. A question whose number was not found is given the
pages it must be on (between the numbers that were found) and named in a
warning; with no numbers found at all, every question shows every page. The
cuts are saved beside the submission (`regions.json`) so a person can move
them (`regions.py`), and grading is never blocked by a cut that is wrong.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Iterable, Sequence

if TYPE_CHECKING:  # pragma: no cover
    from PIL import Image

    from .outline import OutlineItem

# Every free-form warning starts with this, so a run can count them.
FREEFORM_WARNING = "Handwritten pages:"

# Rendering for reading the numbers; the crops use the caller's DPI.
_READ_DPI = 200
# How far right of the page's left margin a question number may sit.
_MARGIN_REACH = 0.10
# Above a number, the crop starts this much higher (a number is often written
# a little below the top of its answer's first line).
_TOP_PAD = 0.012
_LEFT, _RIGHT = 0.02, 0.98
_PAGE_TOP, _PAGE_BOTTOM = 0.01, 0.99

# What OCR reads for a handwritten digit, back to the digit (numbers only).
_DIGIT_LOOKALIKES = str.maketrans({"l": "1", "I": "1", "i": "1", "|": "1", "!": "1",
                                   "O": "0", "o": "0", "D": "0", "S": "5", "s": "5",
                                   "Z": "2", "z": "2", "B": "8", "g": "9", "q": "9"})
_PREFIX_WORDS = ("question", "problem", "prob", "ques", "exercise", "ex", "no", "q", "p", "#")
_PREFIXED = re.compile(
    r"^(?P<prefix>question|problem|prob|ques|exercise|ex|no|q|p|#)\.?\s*"
    r"(?P<number>[0-9lIi|!OoDSsZzBgq]{1,2})(?P<part>[a-h])?\s*[.):\]-]?$",
    re.IGNORECASE,
)
_PUNCTUATED = re.compile(
    r"^\(?(?P<number>[0-9lI|]{1,2})(?:\(?(?P<part>[a-h])\)?)?\s*[.):\]]$",
    re.IGNORECASE,
)
_BARE = re.compile(r"^(?P<number>\d{1,2})(?P<part>[a-h])?$", re.IGNORECASE)
_PART_ONLY = re.compile(r"^\(?(?P<part>[a-h])\s*[.)\]]$")
# Prefixes that are also the start of ordinary words ("pi", "no", "ex"): only
# with real digits after them, never a letter OCR might have made of one.
_DIGITS_ONLY_PREFIXES = frozenset({"p", "no", "ex", "prob", "ques", "exercise"})


@dataclass(frozen=True)
class Word:
    text: str
    box: tuple[float, float, float, float]  # x0, y0, x1, y1, a share of the page
    line: tuple[int, int, int]
    confidence: float = 0.0


@dataclass(frozen=True)
class Marker:
    """A number (or a part's letter) a student wrote to start an answer."""

    page: int  # 1-based
    y: float  # top, a share of the page height
    x: float
    number: int | None
    part: str | None
    text: str
    strength: float  # 1 for "3." or "Q3"; less for a bare "3"


@dataclass(frozen=True)
class Segment:
    page: int  # 1-based
    box: tuple[float, float, float, float]  # x0, y0, x1, y1

    @property
    def bbox_norm(self) -> tuple[float, float, float, float]:
        x0, y0, x1, y1 = self.box
        return (x0, y0, x1 - x0, y1 - y0)


@dataclass(frozen=True)
class FreeformQuestion:
    key: str
    segments: tuple[Segment, ...]
    found: bool  # its own number was found; False = the pages it must be on
    marker: str = ""  # what the student wrote, as read


@dataclass
class FreeformLayout:
    questions: list[FreeformQuestion] = field(default_factory=list)
    markers: list[Marker] = field(default_factory=list)
    page_count: int = 0
    warnings: list[str] = field(default_factory=list)

    @property
    def missing(self) -> list[str]:
        return [item.key for item in self.questions if not item.found]


# ---------------------------------------------------------------- reading


def read_words(image: "Image.Image", *, lang: str = "eng") -> list[Word]:
    """Every word Tesseract reads on a page, with its box as page shares."""
    from opengrader.core.pdf_utils import safe_image_to_data

    width, height = image.size
    data = safe_image_to_data(image.convert("L"), lang=lang, config="--psm 3")
    words: list[Word] = []
    for index, text in enumerate(data.get("text", [])):
        text = (text or "").strip()
        if not text:
            continue
        left, top = data["left"][index], data["top"][index]
        right, bottom = left + data["width"][index], top + data["height"][index]
        try:
            confidence = float(data["conf"][index])
        except (TypeError, ValueError):
            confidence = 0.0
        words.append(
            Word(
                text=text,
                box=(left / width, top / height, right / width, bottom / height),
                line=(data["block_num"][index], data["par_num"][index], data["line_num"][index]),
                confidence=confidence,
            )
        )
    return words


# A second read of just the left margin, for numbers the page read missed:
# a lone mark beside the text is easy for a whole-page read to drop.
_MARGIN_BORDER = 60
# A margin mark of one character that OCR read as a letter, back to its digit
# (handwritten 6s come back as é, b or G). Only for the margin read.
# (b and e are left alone: in the margin they are more often a part's letter.)
_MARGIN_DIGITS = str.maketrans({"é": "6", "è": "6", "G": "6", "s": "3",
                                "S": "5", "+": "4", "z": "2", "Z": "2", "q": "9", "g": "9"})
# A marker whose number could not be read: one mark and its "." or ")" at the
# start of a margin line. It may only fill a gap in the key's order, and
# weighs little, so a number that was read always wins over it.
UNREAD = 0
_UNREAD_STRENGTH = 0.3
_UNREAD_MARK = re.compile(r"^\(?[^\W\d_]\s*[.)]$")


def read_margin_words(image: "Image.Image", right: float, *, lang: str = "eng") -> list[Word]:
    """Words in the strip left of `right` (a share of the page width); boxes
    are page shares. The strip is padded and made black and white first:
    Tesseract drops lone marks on a narrow grey strip, and reads them there."""
    from PIL import ImageOps

    from opengrader.core.pdf_utils import safe_image_to_data

    width, height = image.size
    strip_width = max(1, int(width * right))
    strip = ImageOps.autocontrast(image.convert("L").crop((0, 0, strip_width, height)))
    strip = ImageOps.expand(strip, border=_MARGIN_BORDER, fill=255).point(lambda v: 0 if v < 160 else 255)
    data = safe_image_to_data(strip, lang=lang, config="--psm 6")
    words: list[Word] = []
    for index, text in enumerate(data.get("text", [])):
        text = (text or "").strip()
        if not text:
            continue
        left, top = data["left"][index] - _MARGIN_BORDER, data["top"][index] - _MARGIN_BORDER
        right_px = left + data["width"][index]
        bottom = top + data["height"][index]
        try:
            confidence = float(data["conf"][index])
        except (TypeError, ValueError):
            confidence = 0.0
        words.append(
            Word(
                text=text,
                box=(left / width, top / height, right_px / width, bottom / height),
                line=(-1, index, 0),
                confidence=confidence,
            )
        )
    return words


def margin_right(words: Sequence[Word]) -> float:
    """Where a page's answer text starts: the margin strip ends just before.
    Answers whose lines start at their number's own margin leave a narrow
    strip that still holds the numbers' first characters."""
    lines: dict[tuple[int, int, int], float] = {}
    for word in words:
        lines[word.line] = min(lines.get(word.line, 1.0), word.box[0])
    starts = sorted(lines.values())
    if not starts:
        return 0.2
    body = starts[len(starts) // 2]
    first = starts[min(len(starts) - 1, len(starts) // 10)]
    if body - first > 0.03:
        return max(0.05, body - 0.008)
    return min(0.3, first + 0.05)


def margin_markers(page: int, words: Sequence[Word]) -> list[Marker]:
    markers = []
    for word in words:
        text = word.text
        mark = text.rstrip(".):")
        if len(mark) == 1 and not mark.isdigit():
            text = mark.translate(_MARGIN_DIGITS) + text[1:]
        parsed = parse_marker(text)
        if parsed is None and _UNREAD_MARK.match(word.text):
            markers.append(Marker(page, word.box[1], word.box[0], UNREAD, None, word.text, _UNREAD_STRENGTH))
            continue
        if parsed is None or parsed[0] is None:
            continue
        number, part, strength, _used = parsed
        markers.append(Marker(page, word.box[1], word.box[0], number, part, word.text, strength * 0.9))
    return markers


def merge_markers(primary: Sequence[Marker], extra: Sequence[Marker]) -> list[Marker]:
    """`primary` plus each of `extra` that is not already one of them (the
    same number on the same line). Two reads of one mark that disagree are
    both kept: the key's order decides which it was."""
    merged = list(primary)
    for marker in extra:
        if not any(
            other.page == marker.page
            and abs(other.y - marker.y) < 0.02
            and (other.number == marker.number or marker.number == UNREAD)
            for other in merged
        ):
            merged.append(marker)
    merged.sort(key=lambda m: (m.page, m.y))
    return merged


def _number(text: str) -> int | None:
    digits = text.translate(_DIGIT_LOOKALIKES)
    return int(digits) if digits.isdigit() and 0 < int(digits) < 100 else None


def parse_marker(first: str, second: str = "", gap_after: float = 1.0) -> tuple[int | None, str | None, float, int] | None:
    """(number, part, strength, words used) when a line starting with
    `first` (then `second`) starts an answer, else None. `gap_after` is the
    space before the next word, as a share of the page width."""
    first = first.strip()
    pair = f"{first} {second}".strip() if second else first
    def _prefixed(text: str) -> tuple[int, str | None] | None:
        match = _PREFIXED.match(text)
        if match is None:
            return None
        if match["prefix"].casefold() in _DIGITS_ONLY_PREFIXES and not match["number"].isdigit():
            return None
        number = _number(match["number"])
        return None if number is None else (number, (match["part"] or None) and match["part"].lower())

    if second and first.rstrip(".").casefold() in _PREFIX_WORDS:
        found = _prefixed(pair.replace(" ", "", 1) if first == "#" else pair)
        if found is not None:
            return found[0], found[1], 1.0, 2
    found = _prefixed(first)
    if found is not None:
        return found[0], found[1], 1.0, 1
    match = _PUNCTUATED.match(first)
    if match and (number := _number(match["number"])) is not None:
        return number, (match["part"] or None) and match["part"].lower(), 0.9, 1
    match = _BARE.match(first)
    if match and gap_after > 0.025:
        # A lone number set apart from what follows it, as a margin number is.
        return int(match["number"]), (match["part"] or None) and match["part"].lower(), 0.5, 1
    match = _PART_ONLY.match(first)
    if match:
        return None, match["part"].lower(), 0.8, 1
    return None


def find_markers(pages: Sequence[Sequence[Word]]) -> list[Marker]:
    """Numbers at the start of a line, near the page's left margin."""
    markers: list[Marker] = []
    for page_number, words in enumerate(pages, start=1):
        lines: dict[tuple[int, int, int], list[Word]] = {}
        for word in words:
            lines.setdefault(word.line, []).append(word)
        rows = [sorted(row, key=lambda w: w.box[0]) for row in lines.values()]
        starts = sorted(row[0].box[0] for row in rows if row)
        if not starts:
            continue
        # The margin the answers start at: low, but not the one stray mark.
        margin = starts[min(len(starts) - 1, len(starts) // 10)]
        for row in rows:
            first = row[0]
            if first.box[0] > margin + _MARGIN_REACH:
                continue
            second = row[1].text if len(row) > 1 else ""
            gap = (row[1].box[0] - first.box[2]) if len(row) > 1 else 1.0
            parsed = parse_marker(first.text, second, gap)
            if parsed is None:
                continue
            number, part, strength, used = parsed
            text = " ".join(word.text for word in row[:used])
            # A number further in than the margin weighs less (an indented list).
            strength *= 1.0 - min(0.5, max(0.0, first.box[0] - margin) / (2 * _MARGIN_REACH))
            markers.append(Marker(page_number, first.box[1], first.box[0], number, part, text, strength))
    markers.sort(key=lambda m: (m.page, m.y))
    return markers


# ---------------------------------------------------------------- fitting


def _fit_in_order(markers: Sequence[Marker], expected: Sequence[int]) -> dict[int, Marker]:
    """The markers that read `expected` in order down the pages, the
    strongest such run (a weighted longest common subsequence)."""
    if not markers or not expected:
        return {}
    rows, cols = len(markers), len(expected)
    best = [[0.0] * (cols + 1) for _ in range(rows + 1)]
    for i in range(rows - 1, -1, -1):
        for j in range(cols - 1, -1, -1):
            take = 0.0
            if markers[i].number in (expected[j], UNREAD):
                take = markers[i].strength + best[i + 1][j + 1]
            best[i][j] = max(take, best[i + 1][j], best[i][j + 1])
    found: dict[int, Marker] = {}
    i = j = 0
    while i < rows and j < cols:
        matches = markers[i].number in (expected[j], UNREAD)
        if matches and best[i][j] == markers[i].strength + best[i + 1][j + 1]:
            found[j] = markers[i]
            i, j = i + 1, j + 1
        elif best[i + 1][j] >= best[i][j + 1]:
            i += 1
        else:
            j += 1
    return found


def _position(marker: Marker) -> tuple[int, float]:
    return (marker.page, marker.y)


def fit_markers(markers: Sequence[Marker], items: Sequence["OutlineItem"]) -> dict[str, Marker]:
    """Each graded question's (or part's) own marker, by the answer key's order.

    The questions' numbers are fitted first; a part's letter is then looked
    for only between its question's number and the next question's.
    """
    numbers: list[int] = []
    for item in items:
        if item.number not in numbers:
            numbers.append(item.number)
    numbered = [m for m in markers if m.number is not None and m.part is None]
    by_number = {numbers[j]: marker for j, marker in _fit_in_order(numbered, numbers).items()}
    # "3a)" written as one mark is the number and the part at once.
    joint = [m for m in markers if m.number is not None and m.part is not None]

    anchors: dict[str, Marker] = {}
    parts_placed: dict[int, list[Marker]] = {}
    ordered_numbers = sorted(by_number.items(), key=lambda pair: _position(pair[1]))
    for item in items:
        if item.stem:
            continue
        if item.part is None:
            if item.number in by_number:
                anchors[item.key] = by_number[item.number]
            continue
        start = by_number.get(item.number)
        later = [marker for number, marker in ordered_numbers if start is not None and _position(marker) > _position(start)]
        end = later[0] if later else None

        def _inside(marker: Marker) -> bool:
            after = start is None or _position(marker) >= _position(start)
            before = end is None or _position(marker) < _position(end)
            return after and before

        own = [m for m in joint if m.number == item.number and m.part == item.part and _inside(m)]
        own += [m for m in markers if m.number is None and m.part == item.part and _inside(m)]
        placed = parts_placed.setdefault(item.number, [])
        own = [m for m in own if all(_position(m) > _position(p) for p in placed)]
        if own:
            anchors[item.key] = min(own, key=_position)
            placed.append(anchors[item.key])
        elif start is not None and not placed:
            # The first part starts where its question's number is.
            anchors[item.key] = start
            placed.append(start)
    return anchors


# ---------------------------------------------------------------- regions


def _span(start: tuple[int, float], end: tuple[int, float] | None, page_count: int) -> tuple[Segment, ...]:
    """From one point on the pages to the next (or the end), page by page."""
    end_page, end_y = end if end is not None else (page_count, _PAGE_BOTTOM)
    page, y = start
    segments: list[Segment] = []
    while page <= end_page:
        bottom = end_y if page == end_page else _PAGE_BOTTOM
        top = max(_PAGE_TOP, y)
        if bottom - top > 0.02:
            segments.append(Segment(page, (_LEFT, top, _RIGHT, bottom)))
        page, y = page + 1, _PAGE_TOP
    return tuple(segments)


def layout_questions(
    markers: Sequence[Marker],
    items: Sequence["OutlineItem"],
    page_count: int,
) -> FreeformLayout:
    """Each graded question's crop, from the markers that fit the key."""
    graded = [item for item in items if not item.stem]
    anchors = fit_markers(markers, items)
    layout = FreeformLayout(markers=list(markers), page_count=page_count)
    starts = sorted(
        ((_position(marker), key) for key, marker in anchors.items()),
        key=lambda pair: pair[0],
    )
    points = [point for point, _ in starts]

    def _next_after(point: tuple[int, float]) -> tuple[int, float] | None:
        later = [p for p in points if p > point]
        return later[0] if later else None

    for index, item in enumerate(graded):
        marker = anchors.get(item.key)
        if marker is not None:
            start = (marker.page, max(_PAGE_TOP, marker.y - _TOP_PAD))
            end = _next_after(_position(marker))
            if end is not None:
                end = (end[0], max(_PAGE_TOP, end[1] - _TOP_PAD))
            layout.questions.append(
                FreeformQuestion(item.key, _span(start, end, page_count), True, marker.text)
            )
            continue
        # Not found: somewhere between the questions found before and after it.
        before = [anchors[g.key] for g in graded[:index] if g.key in anchors]
        after = [anchors[g.key] for g in graded[index + 1:] if g.key in anchors]
        start = (before[-1].page, max(_PAGE_TOP, before[-1].y - _TOP_PAD)) if before else (1, _PAGE_TOP)
        end = (after[0].page, max(_PAGE_TOP, after[0].y - _TOP_PAD)) if after else None
        segments = _span(start, end, page_count) or _span((1, _PAGE_TOP), None, page_count)
        layout.questions.append(FreeformQuestion(item.key, segments, False))

    missing = layout.missing
    if not anchors:
        layout.warnings.append(
            f"{FREEFORM_WARNING} no question numbers could be read, so every question "
            "shows all of the pages. Grade from the pages, or mark where each answer is."
        )
    elif missing:
        names = ", ".join(_label(key) for key in missing)
        layout.warnings.append(
            f"{FREEFORM_WARNING} the number for {names} was not found, so "
            f"{'it shows' if len(missing) == 1 else 'they show'} the part of the pages "
            "where it must be. Check those, or mark where the answer is."
        )
    return layout


def _label(key: str) -> str:
    match = re.fullmatch(r"q(\d+)([a-z]?)", key)
    return f"question {match[1]}{match[2]}" if match else key


def numbered_items(markers: Sequence[Marker]) -> list["OutlineItem"]:
    """With no answer key: the questions the paper itself numbers, 1, 2, 3 …
    as the longest run of increasing numbers it shows."""
    from .outline import OutlineItem

    numbered = [m for m in markers if m.number is not None and m.part is None]
    top = max((m.number for m in numbered), default=0)
    found = _fit_in_order(numbered, list(range(1, top + 1)))
    count = max((j + 1 for j in found), default=0)
    return [OutlineItem(f"q{n}", n, None, None, "") for n in range(1, count + 1)]


# ---------------------------------------------------------------- the paper


def render_pages(pdf_path: Path, dpi: int) -> list["Image.Image"]:
    import fitz

    from opengrader.core.pdf_utils import render_page_to_image

    with fitz.open(str(pdf_path)) as doc:
        return [render_page_to_image(doc, index, dpi=dpi, cache=False)[0] for index in range(len(doc))]


def read_markers(pdf_path: Path, *, lang: str = "eng") -> tuple[list[Marker], int]:
    """Every answer-starting number on the paper (two reads: the whole page,
    then the left margin alone), and its page count."""
    images = render_pages(pdf_path, _READ_DPI)
    words = [read_words(image, lang=lang) for image in images]
    markers = find_markers(words)
    extra: list[Marker] = []
    for page, (image, page_words) in enumerate(zip(images, words), start=1):
        strip = read_margin_words(image, margin_right(page_words), lang=lang)
        extra += margin_markers(page, strip)
    return merge_markers(markers, extra), len(images)


def best_layout(
    markers: Sequence[Marker],
    outlines: Sequence[Sequence["OutlineItem"]],
    page_count: int,
) -> tuple[FreeformLayout, Sequence["OutlineItem"]]:
    """The layout of the answer-key version whose questions the paper's
    numbers fit best (with no key, the numbers the paper itself shows)."""
    candidates = [outline for outline in outlines if outline] or [numbered_items(markers)]
    best: tuple[FreeformLayout, Sequence["OutlineItem"]] | None = None
    for items in candidates:
        layout = layout_questions(markers, items, page_count)
        if best is None or len(layout.missing) < len(best[0].missing):
            best = (layout, items)
    return best


def read_freeform(
    pdf_path: Path,
    items: Sequence["OutlineItem"] | None,
    *,
    lang: str = "eng",
) -> FreeformLayout:
    """Find each question of `items` (the answer key's; None numbers them
    from the paper) on a paper written from scratch."""
    markers, page_count = read_markers(pdf_path, lang=lang)
    return best_layout(markers, [items] if items else [], page_count)[0]


def crop_segments(images: Sequence["Image.Image"], segments: Iterable[Segment]) -> "Image.Image":
    """The segments' parts of the pages, one above the next."""
    from PIL import Image

    crops = []
    for segment in segments:
        image = images[segment.page - 1]
        width, height = image.size
        x0, y0, x1, y1 = segment.box
        crops.append(
            image.crop((int(x0 * width), int(y0 * height), int(round(x1 * width)), int(round(y1 * height)))).convert("RGB")
        )
    if not crops:
        return Image.new("RGB", (10, 10), (255, 255, 255))
    if len(crops) == 1:
        return crops[0]
    stitched = Image.new("RGB", (max(c.width for c in crops), sum(c.height for c in crops)), (255, 255, 255))
    y = 0
    for crop in crops:
        stitched.paste(crop, (0, y))
        y += crop.height
    return stitched


# ---------------------------------------------------------------- saved cuts

REGIONS_FILENAME = "regions.json"


def regions_payload(layout: FreeformLayout, *, source: str = "numbers") -> dict:
    """What `regions.json` holds: each question's cut, how it was made, and
    the numbers that were read (so a person moving a cut sees them)."""
    return {
        "version": 1,
        "page_count": layout.page_count,
        "questions": {
            item.key: {
                "segments": [{"page": s.page, "box": list(s.box)} for s in item.segments],
                "found": item.found,
                "by": source if item.found else "guess",
                "marker": item.marker,
            }
            for item in layout.questions
        },
        "markers": [
            {"page": m.page, "y": round(m.y, 4), "x": round(m.x, 4), "text": m.text,
             "number": m.number, "part": m.part}
            for m in layout.markers
        ],
    }


def write_regions(submission_dir: Path, payload: dict) -> Path:
    target = submission_dir / REGIONS_FILENAME
    temporary = target.with_suffix(".tmp")
    temporary.write_text(json.dumps(payload, indent=2))
    temporary.replace(target)
    return target


def read_regions(submission_dir: Path) -> dict | None:
    try:
        data = json.loads((submission_dir / REGIONS_FILENAME).read_text())
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) and isinstance(data.get("questions"), dict) else None
