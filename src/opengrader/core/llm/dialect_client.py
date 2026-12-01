from __future__ import annotations

from dataclasses import dataclass, field

from . import transport, usage
from .dialects import get_dialect
from .errors import LLMError, ResponseTooLong, response_too_long

__all__ = ["DialectConfig", "generate", "list_models"]


@dataclass(frozen=True)
class DialectConfig:
    """Picklable connection data for spawned extraction workers."""

    dialect: str
    host: str
    model: str
    timeout_seconds: float = transport.DEFAULT_TIMEOUT_SECONDS
    num_predict: int = 512
    keep_alive: str | None = None
    max_attempts: int = 4
    api_key: str | None = field(default=None, repr=False, compare=False)
    label: str = ""

    def __post_init__(self) -> None:
        if self.api_key:
            transport.register_secret(self.api_key)

    @property
    def retry_policy(self) -> transport.RetryPolicy:
        if self.max_attempts <= 1:
            return transport.NO_RETRY
        return transport.RetryPolicy(
            max_attempts=self.max_attempts, retry_on_connection_error=True
        )

    @property
    def service(self) -> str:
        return self.label or self.host


def generate(
    *,
    config: DialectConfig,
    prompt: str,
    system_prompt: str | None = None,
    images: list[str] | None = None,
    response_format: dict | None = None,
    num_predict: int | None = None,
    keep_alive: str | None = None,
    options: dict | None = None,
    error_factory: transport.ErrorFactory = LLMError,
) -> str:
    dialect = get_dialect(config.dialect)
    limit = num_predict if num_predict is not None else config.num_predict
    body = dialect.build_body(
        model=config.model,
        prompt=prompt,
        system_prompt=system_prompt,
        images=images,
        response_schema=response_format,
        num_predict=limit,
        keep_alive=keep_alive if keep_alive is not None else config.keep_alive,
        options=options,
    )
    parsed = transport.send_json(
        url=dialect.generate_endpoint(config.host),
        payload=body,
        headers=dialect.auth_headers(config.api_key),
        service=config.service,
        timeout_seconds=config.timeout_seconds,
        error_factory=error_factory,
        retry=config.retry_policy,
    )
    reported = dialect.error_text(parsed)
    if reported:
        raise error_factory(transport.redact(reported))
    # Recorded before the length check: a cut-off reply's tokens were spent.
    usage.record_last(*dialect.reply_usage(parsed))
    if dialect.reply_truncated(parsed):
        raise ResponseTooLong(transport.redact(response_too_long(config.service, limit)))
    return dialect.reply_text(parsed)


def list_models(config: DialectConfig) -> list[str]:
    dialect = get_dialect(config.dialect)
    endpoint = dialect.models_endpoint(config.host)
    if endpoint is None:
        return []
    parsed = transport.send_json(
        url=endpoint,
        payload=None,
        headers=dialect.auth_headers(config.api_key),
        method="GET",
        service=config.service,
        timeout_seconds=config.timeout_seconds,
        error_factory=LLMError,
        retry=config.retry_policy,
    )
    try:
        return dialect.model_names(parsed)
    except ValueError as exc:
        raise LLMError(transport.redact(str(exc))) from exc
