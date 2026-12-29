from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Literal, Mapping

ApiKeyHeaderMode = Literal["X-API-Key", "bearer"]

SDK_VERSION = "0.1.0"
DEFAULT_USER_AGENT = f"tme-orders-sdk-python/{SDK_VERSION}"


@dataclass(frozen=True, slots=True)
class ClientConfig:
    """Immutable configuration for :class:`tme_orders_sdk.TmeClient`.

    Attributes:
        base_url: Base origin URL of the TME Orders API (for example,
            ``"https://orders.toolsdemexico.com"``). Any trailing ``/api/v1``
            suffix or trailing slash is normalized automatically.
        token: Optional Sanctum personal access token sent as
            ``Authorization: Bearer <token>``.
        api_key: Optional scoped API key (``tme_...``) sent via
            ``api_key_header``.
        api_key_header: Header transport mode for ``api_key``. Defaults to
            ``"X-API-Key"``; set to ``"bearer"`` to send
            ``Authorization: Bearer tme_...``.
        timeout_seconds: Socket/HTTP request timeout in seconds.
        max_retries: Maximum number of retry attempts after an initial
            retryable failure (``429``, ``502``/``503``/``504``, or transient
            transport errors on retryable methods).
        retry_backoff_base_seconds: Base delay in seconds for exponential
            backoff with jitter.
        retry_max_delay_seconds: Maximum delay cap in seconds for backoff and
            ``Retry-After`` waits.
        user_agent: User-Agent header sent with every request.
        default_headers: Additional static headers included on every request.
    """

    base_url: str
    token: str | None = None
    api_key: str | None = None
    api_key_header: ApiKeyHeaderMode = "X-API-Key"
    timeout_seconds: float = 30.0
    max_retries: int = 2
    retry_backoff_base_seconds: float = 0.5
    retry_max_delay_seconds: float = 30.0
    user_agent: str = DEFAULT_USER_AGENT
    default_headers: Mapping[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        cleaned_base = self.base_url.strip()
        if not cleaned_base:
            raise ValueError("ClientConfig.base_url must not be empty.")
        if self.timeout_seconds <= 0:
            raise ValueError("ClientConfig.timeout_seconds must be positive.")
        if self.max_retries < 0:
            raise ValueError("ClientConfig.max_retries must be >= 0.")
        if self.retry_backoff_base_seconds < 0:
            raise ValueError("ClientConfig.retry_backoff_base_seconds must be >= 0.")
        if self.retry_max_delay_seconds < 0:
            raise ValueError("ClientConfig.retry_max_delay_seconds must be >= 0.")
        if self.api_key_header not in ("X-API-Key", "bearer"):
            raise ValueError("ClientConfig.api_key_header must be 'X-API-Key' or 'bearer'.")

        object.__setattr__(self, "base_url", cleaned_base)
        object.__setattr__(self, "default_headers", dict(self.default_headers))

    def normalized_api_base_url(self) -> str:
        """Return the normalized ``/api/v1`` base URL without a trailing slash."""
        stripped = self.base_url.rstrip("/")
        if stripped.endswith("/api/v1"):
            return stripped
        return f"{stripped}/api/v1"

    def clone_with(self, **changes: object) -> ClientConfig:
        """Return a shallow copy of this configuration with selected fields replaced."""
        return replace(self, **changes)  # type: ignore[arg-type]
