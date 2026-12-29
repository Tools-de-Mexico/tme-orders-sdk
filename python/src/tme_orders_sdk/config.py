from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Mapping

DEFAULT_BASE_URL = "http://toolsdemexico.net/catalog"
SDK_VERSION = "0.1.0"
DEFAULT_USER_AGENT = f"tme-orders-sdk-python/{SDK_VERSION}"


def validate_no_bearer_authorization(headers: Mapping[str, str]) -> None:
    """Reject ``Authorization: Bearer ...`` headers (reserved exclusively for user sessions)."""
    for key, value in headers.items():
        if key.lower() == "authorization" and value.strip().lower().startswith("bearer"):
            raise ValueError(
                "Bearer token authentication is not permitted in this SDK; use api_key (X-API-Key) instead."
            )


@dataclass(frozen=True, slots=True)
class ClientConfig:
    """Immutable configuration for :class:`tme_orders_sdk.TmeClient`.

    Attributes:
        base_url: Base origin/path URL of the TME Orders server. Defaults to
            ``"http://toolsdemexico.net/catalog"``. Any trailing ``/api/v1``
            suffix or trailing slash is normalized automatically.
        api_key: Optional scoped API key (``tme_...``) sent exclusively via
            the ``X-API-Key`` header.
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
            ``Authorization: Bearer ...`` headers are not permitted.
    """

    base_url: str = DEFAULT_BASE_URL
    api_key: str | None = None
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

        headers_copy = dict(self.default_headers)
        validate_no_bearer_authorization(headers_copy)

        object.__setattr__(self, "base_url", cleaned_base)
        object.__setattr__(self, "default_headers", headers_copy)

    def normalized_api_base_url(self) -> str:
        """Return the normalized ``/api/v1`` base URL without a trailing slash."""
        stripped = self.base_url.rstrip("/")
        if stripped.endswith("/api/v1"):
            return stripped
        return f"{stripped}/api/v1"

    def clone_with(self, **changes: object) -> ClientConfig:
        """Return a shallow copy of this configuration with selected fields replaced."""
        return replace(self, **changes)  # type: ignore[arg-type]
