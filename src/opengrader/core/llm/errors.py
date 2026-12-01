from __future__ import annotations

__all__ = ["LLMError", "TransportError", "ResponseTooLong", "response_too_long"]


class LLMError(RuntimeError):
    """A provider call failed; the message has been redacted."""


class TransportError(LLMError):
    """The HTTP transport failed after retries."""


class ResponseTooLong(LLMError):
    """The model's reply hit the request's length limit and was cut off.

    Never retried: the same limit would cut the same reply off again, at the
    same cost. Nothing from the reply is used — half a JSON object is not an
    answer — so the caller treats it like any other failed call (the answer
    stays in the review queue, the draft is not made). A subclass of
    `LLMError`, so every existing `except LLMError` already handles it.
    """


def response_too_long(service: str, limit: int | None) -> str:
    """The one message every backend raises `ResponseTooLong` with."""
    where = f"the {limit}-token limit" if limit else "the provider's length limit"
    return (
        f"{service}: the reply was cut off at {where} for this request, "
        "so none of it was used"
    )
