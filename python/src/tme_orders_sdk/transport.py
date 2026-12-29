from __future__ import annotations

import json
import mimetypes
import socket
import urllib.error
import urllib.parse
import urllib.request
import uuid
from dataclasses import dataclass
from typing import Any, Mapping, Protocol, Sequence, runtime_checkable

from tme_orders_sdk.exceptions import NetworkError, TimeoutError


@dataclass(frozen=True, slots=True)
class HttpResponse:
    """Raw HTTP response returned by a :class:`Transport` implementation."""

    status_code: int
    headers: Mapping[str, str]
    body: bytes

    def get_header(self, name: str, default: str | None = None) -> str | None:
        """Case-insensitive header lookup."""
        target = name.lower()
        for key, value in self.headers.items():
            if key.lower() == target:
                return value
        return default

    def text(self, encoding: str = "utf-8") -> str:
        """Decode the response body as text."""
        return self.body.decode(encoding, errors="replace")

    def json_data(self) -> Any:
        """Parse the response body as JSON, returning ``None`` for empty bodies."""
        if not self.body:
            return None
        return json.loads(self.body.decode("utf-8"))


@dataclass(frozen=True, slots=True)
class MultipartFile:
    """File part descriptor for ``multipart/form-data`` requests."""

    field_name: str
    filename: str
    content: bytes
    content_type: str = "application/octet-stream"


@runtime_checkable
class Transport(Protocol):
    """Protocol implemented by HTTP transports (standard library or test mocks)."""

    def send(
        self,
        method: str,
        url: str,
        *,
        headers: Mapping[str, str] | None = None,
        body: bytes | None = None,
        timeout_seconds: float = 30.0,
    ) -> HttpResponse:
        """Execute a synchronous HTTP request and return an :class:`HttpResponse`."""
        ...

    def close(self) -> None:
        """Release any underlying transport resources."""
        ...


def _stringify_query_value(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def encode_query_params(params: Mapping[str, Any] | None) -> str:
    """Encode query parameters including nested ``filter[...]`` and ``fields[...]`` maps.

    Args:
        params: Mapping of query parameter names to values, lists, or nested
            mappings. ``None`` values are omitted.

    Returns:
        URL-encoded query string without a leading ``?``.
    """
    if not params:
        return ""

    pairs: list[tuple[str, str]] = []
    for key, value in params.items():
        if value is None:
            continue

        if isinstance(value, Mapping):
            for sub_key, sub_val in value.items():
                if sub_val is None:
                    continue
                encoded_key = f"{key}[{sub_key}]"
                if isinstance(sub_val, (list, tuple)):
                    joined = ",".join(_stringify_query_value(item) for item in sub_val if item is not None)
                    if joined:
                        pairs.append((encoded_key, joined))
                else:
                    pairs.append((encoded_key, _stringify_query_value(sub_val)))
        elif isinstance(value, (list, tuple)):
            joined = ",".join(_stringify_query_value(item) for item in value if item is not None)
            if joined:
                pairs.append((key, joined))
        else:
            pairs.append((key, _stringify_query_value(value)))

    return urllib.parse.urlencode(pairs)


def guess_content_type(filename: str, fallback: str = "application/octet-stream") -> str:
    """Guess a MIME type for ``filename`` using Python's ``mimetypes`` registry."""
    lower = filename.lower()
    if lower.endswith(".ndjson"):
        return "application/x-ndjson"
    if lower.endswith(".webp"):
        return "image/webp"
    guessed, _ = mimetypes.guess_type(filename)
    return guessed or fallback


def encode_multipart_form_data(
    fields: Mapping[str, str | None] | None,
    files: Sequence[MultipartFile],
    *,
    boundary: str | None = None,
) -> tuple[bytes, str]:
    """Build a ``multipart/form-data`` request body and matching ``Content-Type`` header.

    Returns:
        Tuple of ``(body_bytes, content_type_header)``.
    """
    actual_boundary = boundary or f"tme-sdk-{uuid.uuid4().hex}"
    chunks: list[bytes] = []

    if fields:
        for name, value in fields.items():
            if value is None:
                continue
            safe_name = name.replace('"', '\\"')
            chunks.append(
                (
                    f"--{actual_boundary}\r\n"
                    f'Content-Disposition: form-data; name="{safe_name}"\r\n\r\n'
                    f"{value}\r\n"
                ).encode("utf-8")
            )

    for file_part in files:
        safe_field = file_part.field_name.replace('"', '\\"')
        safe_filename = file_part.filename.replace('"', '\\"')
        chunks.append(
            (
                f"--{actual_boundary}\r\n"
                f'Content-Disposition: form-data; name="{safe_field}"; filename="{safe_filename}"\r\n'
                f"Content-Type: {file_part.content_type}\r\n\r\n"
            ).encode("utf-8")
        )
        chunks.append(file_part.content)
        chunks.append(b"\r\n")

    chunks.append(f"--{actual_boundary}--\r\n".encode("utf-8"))
    body = b"".join(chunks)
    content_type = f"multipart/form-data; boundary={actual_boundary}"
    return body, content_type


class UrllibTransport:
    """Zero-dependency HTTP transport backed by :mod:`urllib.request`."""

    def send(
        self,
        method: str,
        url: str,
        *,
        headers: Mapping[str, str] | None = None,
        body: bytes | None = None,
        timeout_seconds: float = 30.0,
    ) -> HttpResponse:
        request = urllib.request.Request(
            url=url,
            data=body,
            headers=dict(headers or {}),
            method=method.upper(),
        )
        try:
            with urllib.request.urlopen(request, timeout=timeout_seconds) as resp:
                resp_headers = {k: v for k, v in resp.headers.items()}
                return HttpResponse(
                    status_code=int(resp.status),
                    headers=resp_headers,
                    body=resp.read(),
                )
        except urllib.error.HTTPError as exc:
            err_headers = {k: v for k, v in exc.headers.items()} if exc.headers else {}
            err_body = exc.read() if exc.fp is not None else b""
            return HttpResponse(
                status_code=int(exc.code),
                headers=err_headers,
                body=err_body,
            )
        except (socket.timeout, builtins_timeout_error()) as exc:
            raise TimeoutError(f"Request timed out after {timeout_seconds}s: {exc}", cause=exc) from exc
        except urllib.error.URLError as exc:
            reason = exc.reason
            if isinstance(reason, (socket.timeout, builtins_timeout_error())):
                raise TimeoutError(
                    f"Request timed out after {timeout_seconds}s: {reason}",
                    cause=exc,
                ) from exc
            raise NetworkError(f"Network error calling {url}: {reason}", cause=exc) from exc
        except OSError as exc:
            raise NetworkError(f"I/O error calling {url}: {exc}", cause=exc) from exc

    def close(self) -> None:
        return None


def builtins_timeout_error() -> type[BaseException]:
    import builtins

    return builtins.TimeoutError
