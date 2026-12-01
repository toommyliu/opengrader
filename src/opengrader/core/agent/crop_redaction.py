"""Painting names and IDs out of the answer images in an assistant packet.

The grading assistant reads each answer from its image, so an image that
shows the student's name is a problem twice: the name must not leave, and
the answer must. Each crop in a packet goes through
`page_redaction.redact_crop`, which paints the identity words and keeps the
rest of the answer, and withholds the image only when an identity can still
be read after painting.

A crop near the top of page 1 can also reach into the Name/ID header, where
a scrawled name Tesseract cannot read in the crop alone would go out
unnoticed. So the page each crop was cut from is looked at too: rendered
from the submission's scan, the page's Name/ID header fields, Name/ID labels
and QR codes are found (`page_redaction.identity_paint_boxes` with no roster
— a whole page shows those far more clearly than a strip of it), and the
part of them inside the crop is painted. The crop's `Source segments` say
where on which page it was cut, so a page box maps to crop pixels. Each page
is read once however many crops come from it.

Why the scan and not the region map's Name/ID boxes: a region map is the
blank template's layout, and a scan sits a little shifted on every sheet; a
template's boxes may also be missing (a teacher's own assignment, or a free
form paper). Reading the page itself is slower but right for every paper.

When the scan is missing, or a crop's segments do not match its size (cut
by hand since), only the crop itself is checked — what the packet did before
— and the report counts those crops so the teacher is told.

Only the packet's copy of a crop is ever painted or removed; the class
folder's own images are never opened for writing.
"""

from __future__ import annotations

import os
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Mapping, Sequence

from opengrader.core.source_location import QuestionSourceSegment

from .page_redaction import Identity, identity_paint_boxes, redact_crop

__all__ = ["CropJob", "CropOutcome", "CropReport", "crop_areas", "redact_crops"]

# Pages are rendered at this resolution to find their Name/ID areas: enough
# for Tesseract to read printed labels, and the boxes are kept normalized.
_PAGE_DPI = 150
# How far a crop's size may be from what its segments say before the
# mapping is not trusted (rounding of the stored segments is far less).
_SIZE_TOLERANCE = 0.03


@dataclass(frozen=True)
class CropJob:
    image: Path  # the packet's copy of the crop: painted in place or removed
    key: str  # "<alias>/<question>"
    own: Identity  # the student's (name, id)
    segments: tuple[QuestionSourceSegment, ...] = ()
    scan: Path | None = None  # the submission's own scan PDF, if it is there


@dataclass(frozen=True)
class CropOutcome:
    key: str
    painted: int = 0  # areas painted out; 0 = the image went in as it was
    layers: tuple[str, ...] = ()
    withheld: str = ""  # what it may show, as `redact_crop`; "" = kept
    page_checked: bool = False  # whether the page's Name/ID areas were known


@dataclass(frozen=True)
class CropReport:
    outcomes: tuple[CropOutcome, ...] = ()

    @property
    def checked(self) -> int:
        return len(self.outcomes)

    @property
    def painted(self) -> int:
        return sum(1 for o in self.outcomes if o.painted and not o.withheld)

    @property
    def withheld(self) -> int:
        return sum(1 for o in self.outcomes if o.withheld)

    @property
    def without_page(self) -> int:
        return sum(1 for o in self.outcomes if not o.page_checked)


@dataclass(frozen=True)
class _PageAreas:
    size: tuple[float, float]  # the page in PDF points (only the ratio matters)
    boxes: tuple[tuple[float, float, float, float], ...] = field(default=())  # normalized x0, y0, x1, y1
    # The page's way up as `identity_paint_boxes` decided it (None: unclear).
    # A crop is cut from the page as scanned, so it lies the same way up.
    orientation: int | None = 0


def _page_areas(scan: Path, page_number: int) -> _PageAreas | None:
    """The page's Name/ID header fields, labels and QR codes, normalized;
    None when the page cannot be rendered or read."""
    try:
        import fitz

        from opengrader.core.pdf_utils import render_page_to_image

        with fitz.open(str(scan)) as doc:
            if not 1 <= page_number <= len(doc):
                return None
            rect = doc[page_number - 1].rect
            image = render_page_to_image(doc, page_number - 1, dpi=_PAGE_DPI, cache=False)[0]
        found = identity_paint_boxes(image)
    except Exception:  # noqa: BLE001 - the crop is still checked on its own
        return None
    if not found.available:
        return None
    width, height = image.size
    return _PageAreas(
        size=(float(rect.width), float(rect.height)),
        boxes=tuple((x0 / width, y0 / height, x1 / width, y1 / height) for x0, y0, x1, y1 in found.boxes),
        orientation=found.orientation,
    )


def crop_areas(
    segments: Sequence[QuestionSourceSegment],
    crop_size: tuple[int, int],
    pages: Mapping[int, "_PageAreas | None"],
) -> list[tuple[float, float, float, float]] | None:
    """The page areas inside the crop, in crop pixels; None when the crop
    cannot be placed on its pages (no segments, a page unknown, or a crop
    whose size does not fit its segments).

    The extractor cuts each segment at the page's own scale and stacks the
    pieces top to bottom, each centred (`ocr.extractor`), so one scale
    factor, found from the total height, places every piece.
    """
    crop_w, crop_h = crop_size
    if not segments or crop_w <= 0 or crop_h <= 0:
        return None
    pieces: list[tuple[QuestionSourceSegment, _PageAreas, float, float]] = []
    for segment in segments:
        page = pages.get(segment.page_number)
        _x, _y, w, h = segment.bbox_norm
        if page is None or w <= 0 or h <= 0:
            return None
        pieces.append((segment, page, w * page.size[0], h * page.size[1]))
    scale = crop_h / sum(height for *_rest, height in pieces)
    expected_w = max(width for _s, _p, width, _h in pieces) * scale
    if abs(expected_w - crop_w) > max(3.0, crop_w * _SIZE_TOLERANCE):
        return None  # cut again by hand, or stored segments that are stale
    boxes: list[tuple[float, float, float, float]] = []
    top = 0.0
    for segment, page, width, height in pieces:
        x, y, w, h = segment.bbox_norm
        left = (crop_w - width * scale) / 2
        for bx0, by0, bx1, by1 in page.boxes:
            ix0, iy0, ix1, iy1 = max(bx0, x), max(by0, y), min(bx1, x + w), min(by1, y + h)
            if ix1 <= ix0 or iy1 <= iy0:
                continue
            boxes.append(
                (
                    left + (ix0 - x) / w * width * scale,
                    top + (iy0 - y) / h * height * scale,
                    left + (ix1 - x) / w * width * scale,
                    top + (iy1 - y) / h * height * scale,
                )
            )
        top += height * scale
    return boxes


def redact_crops(
    crops: Sequence[CropJob], *, classmates: Sequence[Identity] = (), jobs: int | None = None
) -> CropReport:
    """Paint every crop's identities out, in place; remove a crop that
    cannot be cleared. Parallel, as `crop_check.scan_crops`: each Tesseract
    read is its own process, so threads suffice."""
    workers = jobs or min(8, os.cpu_count() or 2)
    wanted = sorted(
        {(job.scan, segment.page_number) for job in crops if job.scan for segment in job.segments},
        key=lambda item: (str(item[0]), item[1]),
    )
    with ThreadPoolExecutor(max_workers=workers) as pool:
        found = list(pool.map(lambda item: _page_areas(*item), wanted))
        pages: dict[tuple[Path, int], _PageAreas | None] = dict(zip(wanted, found))

        def one(job: CropJob) -> CropOutcome:
            return _one(job, pages, classmates)

        return CropReport(outcomes=tuple(pool.map(one, crops)))


def _one(
    job: CropJob, pages: Mapping[tuple[Path, int], _PageAreas | None], classmates: Sequence[Identity]
) -> CropOutcome:
    from PIL import Image

    try:
        with Image.open(job.image) as opened:
            opened.load()
            image = opened.copy()
            image_format = opened.format
    except Exception:  # noqa: BLE001 - a crop that cannot be read cannot be cleared
        job.image.unlink(missing_ok=True)
        return CropOutcome(job.key, withheld="unreadable image")
    areas = None
    orientation = None
    if job.scan is not None:
        own_pages = {segment.page_number: pages.get((job.scan, segment.page_number)) for segment in job.segments}
        areas = crop_areas(job.segments, image.size, own_pages)
        # The crop's way up is its pages' — when they all agree on one.
        ways = {page.orientation if page is not None else None for page in own_pages.values()}
        if len(ways) == 1:
            orientation = ways.pop()
    result = redact_crop(
        image,
        own=job.own,
        classmates=classmates,
        areas=[tuple(round(v) for v in box) for box in areas or ()],  # type: ignore[misc]
        orientation=orientation,
    )
    if result.image is None:
        job.image.unlink(missing_ok=True)
        return CropOutcome(job.key, withheld=result.withheld_reason or "unreadable image", page_checked=areas is not None)
    if result.painted:
        try:
            result.image.save(job.image, format=image_format)
        except Exception:  # noqa: BLE001 - an unpainted copy must not stay
            job.image.unlink(missing_ok=True)
            return CropOutcome(job.key, withheld="unreadable image", page_checked=areas is not None)
    return CropOutcome(job.key, painted=result.painted, layers=result.layers, page_checked=areas is not None)
