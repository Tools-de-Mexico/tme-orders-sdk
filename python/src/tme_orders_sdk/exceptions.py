from __future__ import annotations

from typing import Any, Mapping


class TmeSdkError(Exception):
    """Base exception for all errors raised by the TME Orders Python SDK."""


class TransportError(TmeSdkError):
    """Raised when an HTTP request fails before receiving a valid HTTP response."""

    def __init__(self, message: str, *, cause: BaseException | None = None) -> None:
        super().__init__(message)
        self.cause = cause


class NetworkError(TransportError):
    """Raised on DNS, socket, TLS, or connection failures."""


class TimeoutError(TransportError):  # noqa: A001 - intentional SDK exception name
    """Raised when a connection or read timeout expires."""


class ApiError(TmeSdkError):
    """Raised when the ``/api/v1`` server responds with an HTTP 4xx or 5xx status.

    Attributes:
        status_code: HTTP status code returned by the server.
        message: Human-readable error summary.
        error_code: Machine-readable domain or authentication error code, if any.
        request_id: Server correlation ID from ``X-Request-Id`` or ``meta.request_id``.
        response_body: Raw decoded JSON payload or raw response text.
        headers: Response headers mapping.
    """

    def __init__(
        self,
        message: str,
        *,
        status_code: int,
        error_code: str | None = None,
        request_id: str | None = None,
        response_body: Any = None,
        headers: Mapping[str, str] | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.message = message
        self.error_code = error_code
        self.request_id = request_id
        self.response_body = response_body
        self.headers = dict(headers or {})

    def __str__(self) -> str:
        parts = [f"HTTP {self.status_code}: {self.message}"]
        if self.error_code:
            parts.append(f"[{self.error_code}]")
        if self.request_id:
            parts.append(f"(request_id={self.request_id})")
        return " ".join(parts)


class AuthenticationError(ApiError):
    """Raised on HTTP 401 responses (missing, invalid, revoked, inactive, or expired credentials)."""


class PermissionError(ApiError):  # noqa: A001 - intentional SDK exception name
    """Raised on HTTP 403 responses (missing scope, policy denial, or tenant mismatch)."""


class NotFoundError(ApiError):
    """Raised on HTTP 404 responses when a resource or endpoint does not exist."""


class ValidationError(ApiError):
    """Raised on HTTP 422 responses containing field-level validation errors.

    Attributes:
        errors: Mapping of field names to lists of validation error messages.
    """

    def __init__(
        self,
        message: str,
        *,
        status_code: int = 422,
        errors: Mapping[str, list[str]] | None = None,
        error_code: str | None = None,
        request_id: str | None = None,
        response_body: Any = None,
        headers: Mapping[str, str] | None = None,
    ) -> None:
        super().__init__(
            message,
            status_code=status_code,
            error_code=error_code,
            request_id=request_id,
            response_body=response_body,
            headers=headers,
        )
        self.errors: dict[str, list[str]] = {
            str(key): [str(item) for item in value]
            for key, value in (errors or {}).items()
            if isinstance(value, list)
        }


class DomainRuleError(ApiError):
    """Raised when a business/domain invariant rejects an operation (HTTP 400, 409, or 422 with ``error_code``)."""


class ConflictError(DomainRuleError):
    """Raised on HTTP 409 conflict responses."""


class RateLimitError(ApiError):
    """Raised on HTTP 429 responses when API key or auth route rate limits are exceeded.

    Attributes:
        retry_after: Suggested wait duration in seconds, parsed from JSON
            ``retry_after`` or the ``Retry-After`` HTTP header.
        rate_limit: Configured per-minute limit from ``X-RateLimit-Limit`` if present.
        rate_limit_remaining: Remaining quota from ``X-RateLimit-Remaining`` if present.
    """

    def __init__(
        self,
        message: str,
        *,
        status_code: int = 429,
        retry_after: float | None = None,
        rate_limit: int | None = None,
        rate_limit_remaining: int | None = None,
        error_code: str | None = None,
        request_id: str | None = None,
        response_body: Any = None,
        headers: Mapping[str, str] | None = None,
    ) -> None:
        super().__init__(
            message,
            status_code=status_code,
            error_code=error_code,
            request_id=request_id,
            response_body=response_body,
            headers=headers,
        )
        self.retry_after = retry_after
        self.rate_limit = rate_limit
        self.rate_limit_remaining = rate_limit_remaining


class ServerError(ApiError):
    """Raised on HTTP 5xx server or upstream gateway responses."""


def _header_lookup(headers: Mapping[str, str], name: str) -> str | None:
    target = name.lower()
    for key, value in headers.items():
        if key.lower() == target:
            return value
    return None


def _parse_optional_int(value: str | None) -> int | None:
    if value is None:
        return None
    try:
        return int(value.strip())
    except ValueError:
        return None


def parse_retry_after(
    headers: Mapping[str, str],
    payload: Any = None,
) -> float | None:
    """Extract a numeric ``retry_after`` delay in seconds from JSON body or headers."""
    if isinstance(payload, Mapping) and payload.get("retry_after") is not None:
        try:
            return max(0.0, float(payload["retry_after"]))
        except (TypeError, ValueError):
            pass

    raw_header = _header_lookup(headers, "Retry-After")
    if raw_header is not None:
        try:
            return max(0.0, float(raw_header.strip()))
        except ValueError:
            return None

    return None


def build_api_error(
    status_code: int,
    headers: Mapping[str, str],
    payload: Any,
    raw_text: str = "",
) -> ApiError:
    """Map an HTTP >= 400 response into the structured :class:`ApiError` hierarchy."""
    request_id = _header_lookup(headers, "X-Request-Id")
    error_code: str | None = None
    message = f"Request failed with status {status_code}."
    errors: dict[str, list[str]] | None = None

    if isinstance(payload, Mapping):
        if isinstance(payload.get("message"), str) and payload["message"].strip():
            message = payload["message"]
        if isinstance(payload.get("error_code"), str) and payload["error_code"].strip():
            error_code = payload["error_code"]
        if isinstance(payload.get("errors"), Mapping):
            errors = {
                str(k): [str(v_item) for v_item in v] if isinstance(v, list) else [str(v)]
                for k, v in payload["errors"].items()
            }
        meta = payload.get("meta")
        if request_id is None and isinstance(meta, Mapping):
            meta_req_id = meta.get("request_id")
            if isinstance(meta_req_id, str) and meta_req_id.strip():
                request_id = meta_req_id
    elif raw_text.strip():
        message = raw_text.strip()[:500]

    common_kwargs: dict[str, Any] = {
        "status_code": status_code,
        "error_code": error_code,
        "request_id": request_id,
        "response_body": payload if payload is not None else raw_text,
        "headers": headers,
    }

    if status_code == 401:
        return AuthenticationError(message, **common_kwargs)
    if status_code == 403:
        return PermissionError(message, **common_kwargs)
    if status_code == 404:
        return NotFoundError(message, **common_kwargs)
    if status_code == 409:
        return ConflictError(message, **common_kwargs)
    if status_code == 422:
        if error_code is not None and not errors:
            return DomainRuleError(message, **common_kwargs)
        return ValidationError(message, errors=errors, **common_kwargs)
    if status_code == 400 and error_code is not None:
        return DomainRuleError(message, **common_kwargs)
    if status_code == 429:
        return RateLimitError(
            message,
            retry_after=parse_retry_after(headers, payload),
            rate_limit=_parse_optional_int(_header_lookup(headers, "X-RateLimit-Limit")),
            rate_limit_remaining=_parse_optional_int(_header_lookup(headers, "X-RateLimit-Remaining")),
            **common_kwargs,
        )
    if status_code >= 500:
        return ServerError(message, **common_kwargs)
    return ApiError(message, **common_kwargs)
