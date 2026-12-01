"""GuardedVisionReader paints answer crops before a cloud host sees them.

The fake cloud reader records the BYTES of the file it was handed (and the
path), so a test can tell a painted copy from the caller's original. The
painting itself is `core/agent/page_redaction.redact_crop`; the logic tests
stand in for it, and two tests run the real thing on a drawn crop when
Tesseract is installed.
"""

from __future__ import annotations

import json
import pickle
import shutil
from pathlib import Path

import pytest

from opengrader.core import egress
from opengrader.core.agent import page_redaction
from opengrader.core.ocr import ollama_vlm
from opengrader.core.ocr.ollama_vlm import OllamaVisionConfig
from opengrader.core.ocr.vision_reader import (
    AnswerKeptLocal,
    CloudCallBlocked,
    GuardedVisionReader,
)
from opengrader.core.submissions import processor

CLOUD_HOST = "https://cloud.example"
ROSTER = (("Grace Hopper", "123456789"), ("Alan Turing", "987654321"))

_WORK_OPS = [
    pytest.param("extract_handwriting_only", id="handwriting"),
    pytest.param("extract_question_prompt_and_answer", id="qa"),
]

needs_tesseract = pytest.mark.skipif(
    shutil.which("tesseract") is None, reason="Tesseract is not installed"
)


class _BytesRecorder:
    """A cloud reader that keeps what it was sent: the path and its bytes."""

    def __init__(self, answer: str = "x = 42") -> None:
        self.answer = answer
        self.sent: list[tuple[Path, bytes]] = []

    def _record(self, image_path) -> None:  # noqa: ANN001
        path = Path(image_path)
        self.sent.append((path, path.read_bytes()))

    def extract_handwriting_only(self, *, image_path, math_latex=False):  # noqa: ANN001
        self._record(image_path)
        return self.answer

    def extract_question_prompt_and_answer(self, *, image_path, math_latex=False):  # noqa: ANN001
        self._record(image_path)
        return ("prompt", self.answer)


def _guard(inner, **fields) -> GuardedVisionReader:  # noqa: ANN001
    return GuardedVisionReader(inner=inner, provider="acme", host=CLOUD_HOST, cloud=True, **fields)


def _call(guard: GuardedVisionReader, method: str, path: Path):
    return getattr(guard, method)(image_path=path)


def _crop(path: Path, lines: list[str], *, size: int = 36) -> Path:
    from PIL import Image, ImageDraw, ImageFont

    font = ImageFont.load_default(size=size)
    image = Image.new("RGB", (1100, 90 * len(lines) + 40), "white")
    draw = ImageDraw.Draw(image)
    for index, text in enumerate(lines):
        draw.text((30, 30 + 90 * index), text, fill="black", font=font)
    image.save(path)
    return path


def _plain_crop(path: Path) -> Path:
    from PIL import Image

    Image.new("RGB", (60, 30), "white").save(path)
    return path


def _lines(log: Path) -> list[dict]:
    return [json.loads(raw) for raw in log.read_text().splitlines()] if log.exists() else []


@pytest.fixture
def paint(monkeypatch):
    """Stand in for `redact_crop`: paint a black box (painted=1), find
    nothing (painted=0), or withhold. Records what it was asked."""
    calls: list[dict] = []
    outcome = {"mode": "painted"}

    def _fake(image, *, own=("", ""), classmates=(), **_kw):  # noqa: ANN001
        from PIL import ImageDraw

        calls.append({"own": own, "classmates": tuple(classmates)})
        if outcome["mode"] == "withheld":
            return page_redaction.PageRedaction(image=None, painted=0, withheld_reason="name")
        out = image.convert("RGB")
        if outcome["mode"] == "painted":
            ImageDraw.Draw(out).rectangle((0, 0, 10, 10), fill=(0, 0, 0))
            return page_redaction.PageRedaction(image=out, painted=1, layers=("name",))
        return page_redaction.PageRedaction(image=out, painted=0)

    monkeypatch.setattr(page_redaction, "redact_crop", _fake)
    return outcome, calls


# -- the cloud gets a painted copy -------------------------------------------


@pytest.mark.parametrize("method", _WORK_OPS)
def test_the_cloud_gets_a_painted_copy_never_the_original(method, paint, tmp_path) -> None:
    crop = _plain_crop(tmp_path / "q1.png")
    before = crop.read_bytes()
    inner = _BytesRecorder()

    with egress.recording(tmp_path) as log:
        _call(_guard(inner, classmates=ROSTER), method, crop)

    ((sent_path, sent_bytes),) = inner.sent
    assert sent_path != crop and sent_bytes != before
    assert crop.read_bytes() == before  # the caller's file is untouched
    assert not sent_path.exists()  # the temp copy is gone
    (line,) = _lines(log)
    assert line["redaction"] == "painted" and line["host"] == CLOUD_HOST
    _outcome, calls = paint
    assert calls[0]["classmates"] == ROSTER


def test_a_clean_crop_is_still_sent_as_a_copy_and_logged_clean(paint, tmp_path) -> None:
    paint[0]["mode"] = "clean"
    crop = _plain_crop(tmp_path / "q1.png")
    inner = _BytesRecorder()

    with egress.recording(tmp_path) as log:
        _guard(inner).extract_handwriting_only(image_path=crop)

    ((sent_path, _bytes),) = inner.sent
    assert sent_path != crop and not sent_path.exists()
    assert [line["redaction"] for line in _lines(log)] == ["clean"]


def test_the_temp_copy_is_removed_when_the_cloud_call_fails(paint, tmp_path) -> None:
    crop = _plain_crop(tmp_path / "q1.png")
    seen: list[Path] = []

    class _Boom:
        def extract_handwriting_only(self, *, image_path, math_latex=False):  # noqa: ANN001
            seen.append(Path(image_path))
            raise ConnectionError("503")

    with egress.recording(tmp_path) as log:
        with pytest.raises(ConnectionError):
            _guard(_Boom()).extract_handwriting_only(image_path=crop)

    assert seen and seen[0] != crop and not seen[0].exists()
    assert [line["redaction"] for line in _lines(log)] == ["painted"]  # it may have arrived


def test_for_student_passes_own_to_the_painter(paint, tmp_path) -> None:
    crop = _plain_crop(tmp_path / "q1.png")
    guard = _guard(_BytesRecorder(), classmates=ROSTER).for_student("", "987654321")
    guard.extract_handwriting_only(image_path=crop)
    assert paint[1][0]["own"] == ("Alan Turing", "987654321")


# -- a crop that cannot be cleared stays on this machine ------------------------


@pytest.mark.parametrize("method", _WORK_OPS)
def test_a_withheld_crop_is_read_locally_and_never_sent(method, paint, monkeypatch, tmp_path) -> None:
    paint[0]["mode"] = "withheld"
    crop = _plain_crop(tmp_path / "q1.png")
    local: list[Path] = []

    def _local(*, image_path, config, math_latex=False):  # noqa: ANN001
        local.append(Path(image_path))
        return "local answer" if method == "extract_handwriting_only" else ("p", "local answer")

    monkeypatch.setattr(ollama_vlm, method, _local)
    inner = _BytesRecorder()
    guard = _guard(inner, local_identity_config=OllamaVisionConfig())

    with egress.recording(tmp_path) as log:
        result = _call(guard, method, crop)

    assert "local answer" in result
    assert inner.sent == []  # the cloud reader never saw it
    assert local == [crop]  # the local reader reads the original: it stays here
    (line,) = _lines(log)
    assert line["redaction"] == "kept-local"
    assert line["host"] != CLOUD_HOST and line["provider"] == "ollama"
    assert "input_tokens" not in line


@pytest.mark.parametrize("method", _WORK_OPS)
def test_a_withheld_crop_with_no_local_route_raises_and_is_never_sent(method, paint, tmp_path) -> None:
    paint[0]["mode"] = "withheld"
    crop = _plain_crop(tmp_path / "q1.png")
    inner = _BytesRecorder()

    with egress.recording(tmp_path) as log:
        with pytest.raises(AnswerKeptLocal):
            _call(_guard(inner), method, crop)

    assert inner.sent == []
    (line,) = _lines(log)
    assert line == {**line, "redaction": "kept-local", "host": "", "provider": "none"}


def test_a_local_route_off_this_network_is_not_used(paint, monkeypatch, tmp_path) -> None:
    paint[0]["mode"] = "withheld"

    def _boom(**_kw):
        raise AssertionError("an off-network 'local' reader must not be used")

    monkeypatch.setattr(ollama_vlm, "extract_handwriting_only", _boom)
    inner = _BytesRecorder()
    guard = _guard(inner, local_identity_config=OllamaVisionConfig(host="https://ollama.example.com"))
    with egress.recording(tmp_path):
        with pytest.raises(AnswerKeptLocal):
            guard.extract_handwriting_only(image_path=_plain_crop(tmp_path / "q.png"))
    assert inner.sent == []


def test_a_failing_local_reader_raises_kept_local(paint, monkeypatch, tmp_path) -> None:
    paint[0]["mode"] = "withheld"

    def _down(**_kw):
        raise ConnectionError("no Ollama server")

    monkeypatch.setattr(ollama_vlm, "extract_handwriting_only", _down)
    inner = _BytesRecorder()
    with egress.recording(tmp_path):
        with pytest.raises(AnswerKeptLocal):
            _guard(inner, local_identity_config=OllamaVisionConfig()).extract_handwriting_only(
                image_path=_plain_crop(tmp_path / "q.png")
            )
    assert inner.sent == []


def test_an_unopenable_crop_is_not_sent(tmp_path) -> None:
    """No stand-in: a file that is not an image cannot be checked."""
    bad = tmp_path / "q.png"
    bad.write_bytes(b"not an image")
    inner = _BytesRecorder()
    with egress.recording(tmp_path):
        with pytest.raises(AnswerKeptLocal):
            _guard(inner).extract_handwriting_only(image_path=bad)
    assert inner.sent == []


def test_transcribe_crop_falls_back_to_tesseract_in_review(paint, monkeypatch, tmp_path) -> None:
    paint[0]["mode"] = "withheld"
    monkeypatch.setattr(processor, "_ocr_image_with_confidence", lambda _p, psm=6: ("tesseract text", 97.0))
    inner = _BytesRecorder()
    with egress.recording(tmp_path):
        text, confidence, source, provider = processor.transcribe_crop(
            _plain_crop(tmp_path / "q.png"),
            question_id="Q1",
            vision_reader=_guard(inner),
            progress_callback=lambda _m: None,
        )
    assert inner.sent == []
    assert text == "tesseract text"
    assert confidence == 0.0  # forced down: a person reads it in review
    assert provider is None


# -- local providers and the kill switch -----------------------------------------


@pytest.mark.parametrize("method", _WORK_OPS)
def test_a_local_provider_gets_the_original_unpainted(method, monkeypatch, tmp_path) -> None:
    def _no_paint(*_a, **_kw):
        raise AssertionError("a local provider's crops are not painted")

    monkeypatch.setattr(page_redaction, "redact_crop", _no_paint)
    crop = _plain_crop(tmp_path / "q.png")
    inner = _BytesRecorder()
    guard = GuardedVisionReader(
        inner=inner, provider="ollama", host="http://127.0.0.1:11434", cloud=False, classmates=ROSTER
    )
    with egress.recording(tmp_path) as log:
        _call(guard, method, crop)
    assert [path for path, _b in inner.sent] == [crop]
    assert not log.exists()


def test_the_kill_switch_blocks_before_painting(monkeypatch, tmp_path) -> None:
    def _no_paint(*_a, **_kw):
        raise AssertionError("painting is wasted work once the kill switch is set")

    monkeypatch.setattr(page_redaction, "redact_crop", _no_paint)
    monkeypatch.setenv("OPENGRADER_AI_ALLOW_CLOUD", "0")
    inner = _BytesRecorder()
    with egress.recording(tmp_path) as log:
        with pytest.raises(CloudCallBlocked) as caught:
            _guard(inner).extract_handwriting_only(image_path=_plain_crop(tmp_path / "q.png"))
    assert not isinstance(caught.value, AnswerKeptLocal)
    assert inner.sent == [] and not log.exists()


# -- the log and the summary ----------------------------------------------------


def test_egress_lines_carry_no_content_and_kept_local_is_not_a_send(paint, monkeypatch, tmp_path) -> None:
    guard = _guard(_BytesRecorder(), classmates=ROSTER).for_student("Grace Hopper", "123456789")
    crop = _plain_crop(tmp_path / "q.png")
    with egress.recording(tmp_path) as log:
        guard.extract_handwriting_only(image_path=crop)
        paint[0]["mode"] = "clean"
        guard.extract_handwriting_only(image_path=crop)
        paint[0]["mode"] = "withheld"
        with pytest.raises(AnswerKeptLocal):
            guard.extract_handwriting_only(image_path=crop)

    raw = log.read_text()
    for secret in ("Grace", "Hopper", "123456789", "x = 42", "q.png"):
        assert secret not in raw
    assert [line["redaction"] for line in _lines(log)] == ["painted", "clean", "kept-local"]
    summary = egress.summarize(log)
    assert summary.total_calls == 2  # the kept-local line was not a send
    assert summary.calls_by_host == {CLOUD_HOST: 2}
    assert summary.kept_local == 1
    assert summary.calls_by_redaction == {"painted": 1, "clean": 1}


def test_old_lines_without_a_redaction_field_still_summarize(tmp_path) -> None:
    log = tmp_path / "cloud-egress.jsonl"
    log.write_text(
        '{"at":"2026-09-25T10:00:00+00:00","provider":"acme","host":"h","category":"answer-image","count":1}\n'
    )
    summary = egress.summarize(log)
    assert summary.total_calls == 1 and summary.kept_local == 0 and summary.calls_by_redaction == {}
    assert summary.to_dict()["kept_local"] == 0


def test_the_guard_pickles_with_classmates_and_own() -> None:
    guard = _guard(OllamaVisionConfig(), classmates=ROSTER).for_student("", "123456789")
    restored = pickle.loads(pickle.dumps(guard))
    assert restored == guard and restored.own == ROSTER[0]


# -- the real painter, on a drawn crop --------------------------------------------


def _ocr(data: bytes) -> str:
    import io

    import pytesseract
    from PIL import Image

    return pytesseract.image_to_string(Image.open(io.BytesIO(data)))


@needs_tesseract
def test_a_signed_crop_reaches_the_cloud_without_the_name_or_id(tmp_path) -> None:
    crop = _crop(
        tmp_path / "q1.png",
        ["The answer is 42 because of the rule.", "", "", "Grace Hopper 123456789"],
    )
    before = crop.read_bytes()
    inner = _BytesRecorder()

    with egress.recording(tmp_path) as log:
        _guard(inner, classmates=ROSTER).extract_handwriting_only(image_path=crop)

    ((sent_path, sent_bytes),) = inner.sent
    assert sent_path != crop and crop.read_bytes() == before
    seen = _ocr(sent_bytes)
    assert "Hopper" not in seen and "123456789" not in seen
    assert "42" in seen  # the answer still reads
    assert _lines(log)[0]["redaction"] == "painted"


@needs_tesseract
def test_a_labelled_name_is_painted_even_without_a_roster(tmp_path) -> None:
    crop = _crop(
        tmp_path / "q1.png",
        ["Name: Grace Hopper", "", "", "", "The answer is 42 because of the rule."],
    )
    inner = _BytesRecorder()
    with egress.recording(tmp_path):
        _guard(inner).extract_handwriting_only(image_path=crop)
    ((_path, sent_bytes),) = inner.sent
    seen = _ocr(sent_bytes)
    assert "Hopper" not in seen and "42" in seen


# -- who the crops belong to: the plumbing ------------------------------------------


def test_the_cli_gives_a_cloud_reader_the_class_folder_roster(tmp_path) -> None:
    from opengrader.cli.submission_extractor import _with_class_identities

    (tmp_path / "roster.tsv").write_text("123456789\tGrace Hopper\n987654321\tAlan Turing\n")
    split = tmp_path / "split-submissions"
    split.mkdir()
    guard = _with_class_identities(_guard(_BytesRecorder()), str(split), None, None)
    assert set(guard.classmates) >= set(ROSTER)

    local = GuardedVisionReader(inner=_BytesRecorder(), provider="ollama", host="http://127.0.0.1:11434", cloud=False)
    assert _with_class_identities(local, str(split), None, None) is local


def test_a_qr_code_tells_a_cloud_reader_whose_crops_follow() -> None:
    guard = _guard(_BytesRecorder(), classmates=ROSTER)
    assert processor._reader_for_qr_student(guard, "987654321").own == ROSTER[1]
    assert processor._reader_for_qr_student(guard, None) is guard
    stub = _BytesRecorder()  # a reader that is not a guard is passed through
    assert processor._reader_for_qr_student(stub, "987654321") is stub
