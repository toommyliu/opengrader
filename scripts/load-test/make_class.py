import io
import random
import shutil
from pathlib import Path

import fitz
from PIL import Image, ImageEnhance

SAMPLE = Path(__file__).resolve().parents[2] / "samples/cs146-quiz1"
PAGES_PER_STUDENT = 3


def make_class(folder: Path, students: int) -> None:
    folder.mkdir(parents=True)
    for name in ("qa.md", "template-vA.pdf"):
        shutil.copy(SAMPLE / name, folder / name)

    source = fitz.open(SAMPLE / "submissions.pdf")
    pages = []
    for page in source:
        xref = page.get_images()[0][0]
        image = Image.open(io.BytesIO(source.extract_image(xref)["image"])).convert("RGB")
        pages.append((image, page.get_image_rects(xref)[0]))

    rng = random.Random(195)
    scan = fitz.open()
    for student in range(students):
        first = (student % 2) * PAGES_PER_STUDENT
        for image, rect in pages[first : first + PAGES_PER_STUDENT]:
            copy = image.rotate(rng.uniform(-0.25, 0.25), resample=Image.BICUBIC, fillcolor="white")
            copy = ImageEnhance.Brightness(copy).enhance(rng.uniform(0.97, 1.03))
            buffer = io.BytesIO()
            copy.save(buffer, "JPEG", quality=90)
            page = scan.new_page(width=612, height=792)
            page.insert_image(rect, stream=buffer.getvalue(), keep_proportion=False)
    scan.save(folder / "submissions.pdf")
