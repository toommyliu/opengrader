"""Hiding everything a student wrote on a page, keeping what was printed.

The layout jobs (`layout_split`, `layout_cuts`) show the teacher's AI
assistant whole pages of student work. For those jobs the assistant never
needs to *read* a student's writing: it needs to see the printed page (the
title, the question text, the page number) and *where and how big* each
answer is. So before a page leaves the class folder, every patch of student
writing on it is painted over as a solid grey block. That does not depend on
recognising a name, which handwriting often defeats: a scrawled name is
hidden because it is writing, not because it was read as a name.
`page_redaction` still runs afterwards (header bands, Name/ID labels, QR
codes, roster names, long numbers, and the re-read that withholds a page
that still shows an identity) — grey blocks first, then that.

What is "printed" on a page is learned from a **print reference**:

* the class's **blank template** when there is one: each scan page is lined
  up with the template page it matches, and the template's ink *is* the
  print;
* otherwise **the other copies of the same printed page** in the scan: the
  copies are lined up with each other and a pixel inked on most of them is
  print (each student's writing is in a different place, the print is in
  the same one). It takes at least `MIN_COPIES` copies: with two, a mark on
  one copy and not the other could be either, so nothing is learned.

Ink on a page that the reference does not explain is writing. A page that
matched no printed page at all (scratch paper, an extra sheet) is all
writing. A page with no trustworthy reference (fewer than `MIN_COPIES`
copies and no template) is *not* masked here: the caller falls back to
`page_redaction` alone and says so to the teacher.

Papers written from scratch (`cuts`) usually have no print at all; there
everything is masked except small marks wholly inside the left-margin strip,
where students write their question numbers (the strip `freeform.py` reads),
because those numbers are what the assistant uses to place an answer.

Grey (`WRITING_RGB`) is a student's writing, hidden on purpose; black
(`pdf_utils.REDACTION_RGB`) is an identity `page_redaction` painted out.
Nothing here reads text: masks are made from ink and print alone.
"""

from __future__ import annotations

import math
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Iterable, Sequence

if TYPE_CHECKING:  # pragma: no cover
    import numpy as np
    from PIL import Image

    from opengrader.core.pages.features import PageFeatures

__all__ = [
    "MIN_COPIES",
    "WRITING_RGB",
    "MaskedPage",
    "ScanPrint",
    "TemplatePrint",
    "class_templates",
    "mask_freeform_page",
    "mask_writing",
    "print_from_copies",
    "print_from_template",
]

# Mid grey: clearly not the near-black of an identity painted out
# (REDACTION_RGB), and clearly not paper or pen.
WRITING_RGB = (150, 150, 150)
# Copies of one printed page needed before their common ink is trusted as
# print. Two copies cannot tell print from writing (a mark on one and not on
# the other is either); with three, print is what all of them share.
MIN_COPIES = 3
# A pixel of a page is print when the other copies *like it* have ink
# there: at least MIN_COPIES - 1 of them, and at least this share. High on
# purpose: names written on the same Name line overlap a lot, and with a low
# share a name was "explained" by two other students' names and shown
# (tried at 25% on the cs101 sample: a name stayed readable).
_PRINT_SHARE = 0.75
# "Like it": one matched printed page may hold several versions of the
# assignment that share a header (the cs101 sample: versions A and B of
# page 2 were matched as one page). Only the copies whose ink agrees with
# this page's nearly as well as the best-agreeing copy count: the same
# version agrees ~0.75 on that sample, the other version ~0.4.
_LIKE_BEST = 0.8
# Agreement is measured on a grid this many times coarser (fast; print
# lines are still lines there).
_AGREE_SCALE = 4
# A scan page lines up with a template page or another copy only with this
# many SIFT matches agreeing (`split._TEMPLATE_INLIERS`): fewer is chance.
_MATCH_INLIERS = 40
# Dark enough to be ink: this much darker than the paper, within bounds. A
# generous level on purpose: faint pencil must count as writing.
_INK_BELOW_PAPER = 50
_INK_LEVEL_RANGE = (140, 215)
# A vector template is crisp; its print on a scan is a little thicker and
# lined up only to a pixel or two: grow it this much (inches) before it may
# cover a scan's ink. Copies are already scans: they need less.
_TEMPLATE_GROW_IN = 0.03
_COPIES_GROW_IN = 0.013
_VOTE_GROW_IN = 0.007
# Writing within this distance (inches; across, down) is one block — a
# handwritten word, not each letter — so the assistant sees words and lines.
_JOIN_IN = (0.075, 0.04)
# Extra margin around each block (inches) so no stroke edge shows.
_PAD_IN = 0.02
# A block with less ink than this (square inches) is scanner dust, not
# writing: nobody can read a speck, and painting specks clutters the page.
_MIN_INK_SQ_IN = 0.0006
# Cuts: a mark in the left-margin strip is kept only when it is this small
# (a share of the page): a question number, not a line of an answer.
_MARGIN_MARK_MAX = (0.09, 0.05)
# ... and the strip is `freeform.margin_right`'s, this much wider (a share
# of the page width): a number written a little in from the margin.
_MARGIN_WIDEN = 0.015
# Pages are lined up on copies this many pixels long: 2.4x faster than the
# catalog's 1400 (0.14 s a page, not 0.33, on the cs101 sample) with ~600
# features still, and a pixel of error there is under 2 pixels at 150 dpi,
# well inside the margins below.
_MATCH_SIDE = 1000
# The grid a catalog group's print is learned on (its pages are lined up in
# shares of a page, so any fine enough grid will do; the scan's own dpi is used
# for groups matched here).
_FRAME_DPI = 150


@dataclass(frozen=True)
class MaskedPage:
    """One page with its writing hidden, or why it could not be."""

    image: "Image.Image | None"  # None: no trustworthy print reference here
    blocks: int = 0  # grey blocks painted
    reference: str = ""  # "template", "copies", "no-print" (all ink is writing), or "" when image is None
    reason: str = ""  # plain words for the teacher when image is None
    kept: int = 0  # cuts: margin marks left visible


# -- the mask itself ------------------------------------------------------------


def _px(inches: float, dpi: float) -> int:
    return max(1, round(inches * dpi))


def _ink(gray: "np.ndarray") -> "np.ndarray":
    """Pixels dark enough to be ink, judged against this page's own paper."""
    import numpy as np

    paper = float(np.percentile(gray, 75))
    low, high = _INK_LEVEL_RANGE
    level = min(high, max(low, paper - _INK_BELOW_PAPER))
    return gray < level


def _grow(mask: "np.ndarray", radius: int) -> "np.ndarray":
    import cv2
    import numpy as np

    if radius <= 0:
        return mask
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * radius + 1, 2 * radius + 1))
    return cv2.dilate(mask.astype(np.uint8), kernel) > 0


def _gray(image: "Image.Image") -> "np.ndarray":
    import numpy as np

    return np.asarray(image.convert("L"))


def writing_blocks(
    gray: "np.ndarray", print_mask: "np.ndarray | None", *, dpi: float
) -> list[tuple[int, int, int, int]]:
    """Boxes (x0, y0, x1, y1, pixels, end exclusive) around every patch of ink
    the print mask does not cover. `print_mask` is on the page's own pixels;
    None means nothing on the page is print."""
    import cv2
    import numpy as np

    ink = _ink(gray)
    writing = ink if print_mask is None else ink & ~print_mask
    if not writing.any():
        return []
    join = cv2.getStructuringElement(cv2.MORPH_RECT, (2 * _px(_JOIN_IN[0], dpi) + 1, 2 * _px(_JOIN_IN[1], dpi) + 1))
    joined = cv2.dilate(writing.astype(np.uint8), join)
    count, labels, stats, _ = cv2.connectedComponentsWithStats(joined, connectivity=8)
    # Ink per block: specks are dropped by how much ink they hold, after
    # joining, so faint writing broken into dots still counts as one word.
    ink_count = np.bincount(labels[writing], minlength=count)
    least = max(4, round(_MIN_INK_SQ_IN * dpi * dpi))
    pad = _px(_PAD_IN, dpi)
    height, width = gray.shape
    boxes = []
    for label in range(1, count):
        if ink_count[label] < least:
            continue
        x, y, w, h = (int(v) for v in stats[label, :4])
        boxes.append((max(0, x - pad), max(0, y - pad), min(width, x + w + pad), min(height, y + h + pad)))
    return boxes


def _paint(image: "Image.Image", boxes: Iterable[tuple[int, int, int, int]]) -> "Image.Image":
    from PIL import ImageDraw

    page = image.convert("RGB")  # always a copy: the caller's image is untouched
    draw = ImageDraw.Draw(page)
    for x0, y0, x1, y1 in boxes:
        draw.rectangle((x0, y0, x1 - 1, y1 - 1), fill=WRITING_RGB)
    return page


def mask_writing(
    image: "Image.Image", print_mask: "np.ndarray | None", *, dpi: float
) -> tuple["Image.Image", int]:
    """The page with every patch of writing painted grey, and how many patches.

    `print_mask` (booleans, the page's height x width) marks what is printed;
    None means nothing is (a scratch sheet): every inked patch is painted.
    A patch is painted as a whole box, so a stroke that crosses print is
    hidden with the print under it: err toward hiding."""
    boxes = writing_blocks(_gray(image), print_mask, dpi=dpi)
    return _paint(image, boxes), len(boxes)


# -- print references -------------------------------------------------------------


def print_from_template(template: "Image.Image", *, dpi: float) -> "np.ndarray":
    """A blank template page's ink, grown to cover the same print on a scan."""
    return _grow(_ink(_gray(template)), _px(_TEMPLATE_GROW_IN, dpi))


def _vote(copy: "np.ndarray", dpi: float) -> "np.ndarray":
    return _grow(copy, _px(_VOTE_GROW_IN, dpi))


def _coarse(mask: "np.ndarray") -> "np.ndarray":
    import cv2
    import numpy as np

    height, width = mask.shape
    size = (max(1, width // _AGREE_SCALE), max(1, height // _AGREE_SCALE))
    return cv2.resize(mask.astype(np.uint8), size, interpolation=cv2.INTER_AREA) > 0


def _agreement(own: "np.ndarray", other: "np.ndarray") -> float:
    """Share of this copy's (coarse) ink the other copy also has, give or take a cell."""
    inked = int(own.sum())
    return 0.0 if inked == 0 else float((own & _grow(other, 1)).sum()) / inked


def _alike(own: "np.ndarray", others: Sequence["np.ndarray"]) -> list[int]:
    """Indexes of the other copies printed like this one (see `_LIKE_BEST`)."""
    mine = _coarse(own)
    scores = [_agreement(mine, _coarse(other)) for other in others]
    best = max(scores, default=0.0)
    return [i for i, score in enumerate(scores) if best > 0 and score >= _LIKE_BEST * best]


def print_from_copies(own: "np.ndarray", others: Sequence["np.ndarray"], *, dpi: float) -> "np.ndarray | None":
    """The print one copy shares with the other copies of its page.

    `own` and `others` are ink masks lined up on one frame (same shape). A
    pixel is print when at least `MIN_COPIES - 1` of the other copies printed
    like this one — and at least `_PRINT_SHARE` of them — have ink there:
    what this copy has and they do not is its own writing. None when there
    are too few such copies to tell print from writing."""
    import numpy as np

    alike = _alike(own, others)
    if len(alike) < MIN_COPIES - 1:
        return None
    votes = np.zeros(own.shape, dtype=np.uint16)
    for index in alike:
        votes += _vote(others[index], dpi)
    need = max(MIN_COPIES - 1, math.ceil(_PRINT_SHARE * len(alike)))
    return _grow(votes >= need, _px(_COPIES_GROW_IN, dpi))


def _pixel_matrix(homography: "np.ndarray", page_size: tuple[int, int], ref_size: tuple[int, int]) -> "np.ndarray":
    """Page pixels -> reference pixels, from a homography on normalized (0-1) coordinates."""
    import numpy as np

    to_norm = np.diag([1.0 / page_size[0], 1.0 / page_size[1], 1.0])
    to_px = np.diag([float(ref_size[0]), float(ref_size[1]), 1.0])
    return to_px @ homography @ to_norm


def _to_reference(mask: "np.ndarray", homography: "np.ndarray", ref_size: tuple[int, int]) -> "np.ndarray":
    import cv2
    import numpy as np

    height, width = mask.shape
    matrix = _pixel_matrix(homography, (width, height), ref_size)
    return cv2.warpPerspective(mask.astype(np.uint8), matrix, ref_size, flags=cv2.INTER_NEAREST) > 0


def _onto_page(reference: "np.ndarray", homography: "np.ndarray", page_size: tuple[int, int]) -> "np.ndarray":
    """A reference-frame mask laid onto a page, given the page -> reference homography."""
    import cv2
    import numpy as np

    ref_size = (reference.shape[1], reference.shape[0])
    matrix = _pixel_matrix(homography, page_size, ref_size)
    warped = cv2.warpPerspective(
        reference.astype(np.uint8), matrix, page_size,
        flags=cv2.INTER_NEAREST | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_CONSTANT, borderValue=0,
    )
    return warped > 0


def _features(image: "Image.Image") -> "PageFeatures":
    """SIFT features on a copy at most `_MATCH_SIDE` pixels long."""
    import cv2

    from opengrader.core.pages.features import page_features

    gray = _gray(image)
    scale = min(1.0, _MATCH_SIDE / max(gray.shape))
    if scale < 1.0:
        size = (round(gray.shape[1] * scale), round(gray.shape[0] * scale))
        gray = cv2.resize(gray, size, interpolation=cv2.INTER_AREA)
    return page_features(gray)


@dataclass
class TemplatePrint:
    """The print of every page of the class's blank template(s), ready to be
    lined up with a scan page."""

    dpi: float
    masks: list["np.ndarray"] = field(default_factory=list)
    features: list["PageFeatures"] = field(default_factory=list)

    @classmethod
    def load(cls, templates: Sequence[Path], *, dpi: float) -> "TemplatePrint":
        import fitz

        from opengrader.core.pdf_utils import render_page_to_image

        found = cls(dpi=dpi)
        for template in templates:
            try:
                with fitz.open(str(template)) as doc:
                    for index in range(len(doc)):
                        image = render_page_to_image(doc, index, dpi=dpi, cache=False)[0]
                        found.masks.append(print_from_template(image, dpi=dpi))
                        found.features.append(_features(image))
            except Exception:  # noqa: BLE001 - an unreadable template is no reference
                continue
        return found

    def __bool__(self) -> bool:
        return bool(self.masks)

    def match(self, features: "PageFeatures") -> "tuple[int, np.ndarray] | None":
        """(template page index, page -> template homography) of the best
        match, or None when no template page matches well enough."""
        from opengrader.core.pages.features import align

        best: tuple[int, int, "np.ndarray"] | None = None
        for index, reference in enumerate(self.features):
            alignment = align(features, reference)
            if alignment is None or alignment.inliers < _MATCH_INLIERS:
                continue
            if best is None or alignment.inliers > best[0]:
                best = (alignment.inliers, index, alignment.homography)
        return None if best is None else (best[1], best[2])

    def print_on(self, image: "Image.Image", features: "PageFeatures | None" = None) -> "np.ndarray | None":
        """The template's print laid onto this page, or None when it matches none."""
        found = self.match(features if features is not None else _features(image))
        if found is None:
            return None
        index, homography = found
        return _onto_page(self.masks[index], homography, image.size)


def class_templates(class_folder: Path, *also: "Path | None", exclude: Iterable[Path] = ()) -> list[Path]:
    """Every blank template PDF the class could have: the one the pipeline
    uses, one saved in the folder's settings, and any PDF in the class folder
    named like a template ('blank', 'template' — one per version, say)."""
    from opengrader.core.class_folder import _TEMPLATE_WORDS, _visible_children, _words

    candidates: list[Path] = [Path(p) for p in also if p]
    try:
        from opengrader.core.pipeline_settings import load_folder_settings

        saved = load_folder_settings(class_folder)
        if saved and saved.blank_template:
            path = Path(saved.blank_template)
            candidates.append(path if path.is_absolute() else class_folder / path)
    except Exception:  # noqa: BLE001 - settings are optional here
        pass
    candidates += [
        p for p in _visible_children(Path(class_folder))
        if p.is_file() and p.suffix.lower() == ".pdf" and _words(p) & _TEMPLATE_WORDS
    ]
    skip = {Path(p).resolve() for p in exclude}
    out: list[Path] = []
    for path in candidates:
        resolved = path.expanduser().resolve()
        if resolved.is_file() and resolved.suffix.lower() == ".pdf" and resolved not in skip and resolved not in out:
            out.append(resolved)
    return out


# -- a whole scan -------------------------------------------------------------------


@dataclass
class _Plan:
    """How one scan page's print is known."""

    kind: str  # "template", "copies", "no-print", "none"
    template: int = -1
    group: str = ""
    homography: "np.ndarray | None" = None
    reason: str = ""


@dataclass
class ScanPrint:
    """Print references for every page of one scan, worked out once, then
    applied page by page (`mask`), so pages can be rendered in batches."""

    dpi: float
    plans: dict[int, _Plan] = field(default_factory=dict)  # 1-based scan page
    templates: TemplatePrint | None = None
    # group -> (its frame's size, [(scan page, its ink on the frame, packed)])
    groups: dict[str, "tuple[tuple[int, int], list[tuple[int, np.ndarray]]]"] = field(default_factory=dict)
    source: str = ""  # where the grouping came from: "catalog", "matched here", or "" (no copies were needed)
    # Why the split stage's catalog was not used, when it was looked for and
    # refused: "none present", "of another scan", "wrong page count",
    # "unreadable (ValueError)". "" when it was used or never needed. Plain
    # words, no names: the teacher's notes say it so a fallback is never silent.
    catalog_refused: str = ""

    @classmethod
    def build(
        cls,
        scan: Path,
        page_count: int,
        *,
        dpi: float,
        templates: Sequence[Path] = (),
        catalog_dir: Path | None = None,
        jobs: int | None = None,
    ) -> "ScanPrint":
        """Line every page up with a template page, else with its copies.

        The split stage's page catalog says which pages are copies of one
        printed page when it exists; without it the pages are grouped here
        by the same matching (no reading: `build_catalog` also reads every
        page's text, which took 38 s on a 17-page scan)."""
        import fitz

        from opengrader.core.pdf_utils import render_page_to_image

        found = cls(dpi=dpi)
        found.templates = TemplatePrint.load(templates, dpi=dpi) if templates else None

        def features_of(number: int) -> "PageFeatures":
            with fitz.open(str(scan)) as doc:
                return _features(render_page_to_image(doc, number - 1, dpi=dpi, cache=False)[0])

        from concurrent.futures import ThreadPoolExecutor

        numbers = list(range(1, page_count + 1))
        workers = jobs or min(8, os.cpu_count() or 2)
        templates_found = found.templates
        with ThreadPoolExecutor(max_workers=workers) as pool:
            # OpenCV lets go of the GIL: rendering, features and matching run side by side.
            features = dict(zip(numbers, pool.map(features_of, numbers)))
            hits = dict(zip(numbers, pool.map(lambda n: templates_found.match(features[n]), numbers))) if templates_found else {}

        unmatched: list[int] = []
        for number in numbers:
            hit = hits.get(number)
            if hit is not None:
                found.plans[number] = _Plan("template", template=hit[0], homography=hit[1])
            else:
                unmatched.append(number)

        if unmatched:
            groups, found.catalog_refused = _catalog_groups(scan, page_count, catalog_dir)
            if groups is not None:
                found.source = "catalog"
            else:
                groups = _group_pages(unmatched, features)
                found.source = "matched here"
            members: dict[str, list[tuple[int, "np.ndarray"]]] = {}
            for number in unmatched:
                group, homography = groups.get(number, (None, None))
                if group is None:
                    found.plans[number] = _Plan("no-print")
                else:
                    members.setdefault(group, []).append((number, homography))
                    found.plans[number] = _Plan("copies", group=group, homography=homography)
            found._learn_copies(scan, members, groups)
            anything_known = bool(found.groups) or any(p.kind == "template" for p in found.plans.values())
            for number in unmatched:
                plan = found.plans[number]
                if plan.kind == "copies" and plan.group not in found.groups:
                    size = len(members.get(plan.group, []))
                    found.plans[number] = _Plan(
                        "none",
                        reason=(
                            f"this printed page appears {size} time(s) in the scan and there is no blank template "
                            f"to compare with; at least {MIN_COPIES} copies are needed to tell print from writing"
                        ),
                    )
                elif plan.kind == "no-print" and not anything_known:
                    # Nothing in this scan could be lined up: a page that
                    # matched nothing may be a printed page seen once, not a
                    # scratch sheet. Say so rather than grey out its print.
                    found.plans[number] = _Plan(
                        "none",
                        reason="no blank template and no other copy of this page to tell print from writing",
                    )
        return found

    def _learn_copies(
        self,
        scan: Path,
        members: dict[str, list[tuple[int, "np.ndarray"]]],
        groups: dict[int, tuple[str | None, "np.ndarray | None"]],
    ) -> None:
        """Each group's copies lined up on its frame (packed: a 200-page scan
        stays small); a page's print is worked out from the others when it is
        masked."""
        import fitz
        import numpy as np

        from opengrader.core.pdf_utils import render_page_to_image

        frames = getattr(groups, "frames", {})
        with fitz.open(str(scan)) as doc:
            for group, pages in members.items():
                if len(pages) < MIN_COPIES:
                    continue
                size = frames.get(group)
                copies = []
                for number, homography in pages:
                    gray = _gray(render_page_to_image(doc, number - 1, dpi=self.dpi, cache=False)[0])
                    if size is None:
                        size = (gray.shape[1], gray.shape[0])
                    copies.append(_to_reference(_ink(gray), homography, size))
                self.groups[group] = (size, [(number, np.packbits(copy)) for (number, _h), copy in zip(pages, copies)])

    def plan(self, number: int) -> _Plan:
        return self.plans.get(number, _Plan("none", reason="this page was not looked at"))

    def mask(self, number: int, image: "Image.Image") -> MaskedPage:
        """Scan page `number` (rendered at this object's dpi) with its writing hidden."""
        try:
            plan = self.plan(number)
            if plan.kind == "template" and self.templates is not None:
                print_mask = _onto_page(self.templates.masks[plan.template], plan.homography, image.size)
            elif plan.kind == "copies":
                import numpy as np

                frame, copies = self.groups[plan.group]
                count = frame[0] * frame[1]
                own = _to_reference(_ink(_gray(image)), plan.homography, frame)
                others = [
                    np.unpackbits(packed, count=count).reshape(frame[1], frame[0]).astype(bool)
                    for other, packed in copies
                    if other != number
                ]
                shared = print_from_copies(own, others, dpi=self.dpi)
                if shared is None:
                    return MaskedPage(None, reason="too few other copies of this page to tell print from writing")
                print_mask = _onto_page(shared, plan.homography, image.size)
            elif plan.kind == "no-print":
                print_mask = None
            else:
                return MaskedPage(None, reason=plan.reason)
            page, blocks = mask_writing(image, print_mask, dpi=self.dpi)
            return MaskedPage(page, blocks, plan.kind)
        except Exception as exc:  # noqa: BLE001 - the caller falls back, never sends it unmasked unannounced
            return MaskedPage(None, reason=f"the writing could not be found ({exc.__class__.__name__})")


class _Groups(dict):
    """scan page -> (group, page -> group-frame homography); `.frames` holds
    each group's frame size in pixels when it is not the page's own."""

    frames: dict[str, tuple[int, int]]


def _catalog_groups(
    scan: Path, page_count: int, catalog_dir: Path | None
) -> "tuple[_Groups | None, str]":
    """The split stage's own grouping, when its catalog is of this very scan,
    else (None, why not) so the caller can say it fell back and why."""
    if catalog_dir is None or not (Path(catalog_dir) / "catalog.json").is_file():
        return None, "none present"
    try:
        from opengrader.core.pages.catalog import load_catalog

        catalog = load_catalog(Path(catalog_dir))
        target = Path(scan).resolve()
        if len(catalog.matches) != page_count:
            return None, "wrong page count"
        if any(m.page.pdf.resolve() != target or m.page.index != i for i, m in enumerate(catalog.matches)):
            return None, "of another scan"
        groups = _Groups()
        groups.frames = {}
        for number, match in enumerate(catalog.matches, start=1):
            if match.group is None or match.homography is None or match.group not in catalog.groups:
                groups[number] = (None, None)
            else:
                groups[number] = (match.group, match.homography)
        import fitz

        with fitz.open(str(target)) as doc:
            for group_id, group in catalog.groups.items():
                # The group's frame is its reference page, turned as the
                # catalog turned it; homographies are in shares of a page,
                # so only its shape and a fine enough grid matter.
                rect = doc[group.reference.index].rect
                size = (round(rect.width * _FRAME_DPI / 72), round(rect.height * _FRAME_DPI / 72))
                groups.frames[group_id] = size[::-1] if group.reference_turns % 2 else size
        return groups, ""
    except Exception as exc:  # noqa: BLE001 - a catalog that cannot be used is matched again here, and says so
        return None, f"unreadable ({exc.__class__.__name__})"


def _group_pages(numbers: Sequence[int], features: dict[int, "PageFeatures"]) -> _Groups:
    """Copies of one printed page, matched to each other (no reading).

    The first page of a group is its frame; a page joins the group whose
    first page it lines up with best. A page with too few features (blank)
    or matching nothing starts its own group of one."""
    import numpy as np

    from opengrader.core.pages.features import align

    groups = _Groups()
    groups.frames = {}
    heads: list[tuple[str, int]] = []
    for number in numbers:
        feats = features[number]
        best: tuple[int, str, "np.ndarray"] | None = None
        for group, head in heads:
            alignment = align(feats, features[head])
            if alignment is not None and alignment.inliers >= _MATCH_INLIERS and (best is None or alignment.inliers > best[0]):
                best = (alignment.inliers, group, alignment.homography)
        if best is not None:
            groups[number] = (best[1], best[2])
        elif feats.count >= _MATCH_INLIERS:
            group = f"m{len(heads) + 1:02d}"
            heads.append((group, number))
            groups[number] = (group, np.eye(3))
        else:
            groups[number] = (None, None)
    # A "group" of one page is a page that matched no other: no print known.
    sizes: dict[str, int] = {}
    for group, _h in groups.values():
        if group is not None:
            sizes[group] = sizes.get(group, 0) + 1
    for number, (group, _h) in list(groups.items()):
        if group is not None and sizes[group] == 1:
            groups[number] = (None, None)
    return groups


# -- a page written from scratch (cuts) ---------------------------------------------


def _margin_keep(boxes: Sequence[tuple[int, int, int, int]], size: tuple[int, int]) -> set[int]:
    """Indexes of the blocks that are question numbers in the left margin:
    small, and wholly left of the strip `freeform.margin_right` reads."""
    from opengrader.core.pages.freeform import Word, margin_right

    width, height = size
    norm = [(x0 / width, y0 / height, x1 / width, y1 / height) for x0, y0, x1, y1 in boxes]
    # Lines: blocks whose heights overlap by half the smaller one.
    order = sorted(range(len(norm)), key=lambda i: (norm[i][1] + norm[i][3]) / 2)
    line_of: dict[int, int] = {}
    lines: list[tuple[float, float]] = []
    for i in order:
        top, bottom = norm[i][1], norm[i][3]
        for n, (lt, lb) in enumerate(lines):
            if min(bottom, lb) - max(top, lt) > 0.5 * min(bottom - top, lb - lt):
                line_of[i] = n
                lines[n] = (min(lt, top), max(lb, bottom))
                break
        else:
            line_of[i] = len(lines)
            lines.append((top, bottom))
    words = [Word("", norm[i], (0, line_of[i], 0)) for i in range(len(norm))]
    right = margin_right(words) + _MARGIN_WIDEN
    return {
        i for i, (x0, y0, x1, y1) in enumerate(norm)
        if x1 <= right and x1 - x0 <= _MARGIN_MARK_MAX[0] and y1 - y0 <= _MARGIN_MARK_MAX[1]
    }


def mask_freeform_page(
    image: "Image.Image", *, dpi: float, templates: TemplatePrint | None = None
) -> MaskedPage:
    """A page written from scratch with its writing hidden, except the small
    marks in the left margin (the question numbers). Where the page matches
    a blank template page, its print is kept too."""
    try:
        print_mask = templates.print_on(image) if templates else None
        gray = _gray(image)
        boxes = writing_blocks(gray, print_mask, dpi=dpi)
        keep = _margin_keep(boxes, image.size)
        page = _paint(image, (box for i, box in enumerate(boxes) if i not in keep))
        return MaskedPage(page, len(boxes) - len(keep), "template" if print_mask is not None else "no-print", kept=len(keep))
    except Exception as exc:  # noqa: BLE001 - the caller decides; nothing unmasked is returned
        return MaskedPage(None, reason=f"the writing could not be found ({exc.__class__.__name__})")
