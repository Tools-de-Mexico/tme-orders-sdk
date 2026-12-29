from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Callable, Mapping

from tme_orders_sdk.transport import HttpResponse


@dataclass
class RecordedRequest:
    method: str
    url: str
    headers: dict[str, str]
    body: bytes | None
    timeout_seconds: float


ResponseFactory = Callable[[RecordedRequest], HttpResponse]


class RecordingTransport:
    """In-memory mock transport that records requests and replays scripted responses."""

    def __init__(self, handlers: list[HttpResponse | ResponseFactory | BaseException] | None = None) -> None:
        self.requests: list[RecordedRequest] = []
        self._queue: list[HttpResponse | ResponseFactory | BaseException] = list(handlers or [])
        self.closed = False

    def enqueue(self, item: HttpResponse | ResponseFactory | BaseException) -> None:
        self._queue.append(item)

    def send(
        self,
        method: str,
        url: str,
        *,
        headers: Mapping[str, str] | None = None,
        body: bytes | None = None,
        timeout_seconds: float = 30.0,
    ) -> HttpResponse:
        recorded = RecordedRequest(
            method=method,
            url=url,
            headers=dict(headers or {}),
            body=body,
            timeout_seconds=timeout_seconds,
        )
        self.requests.append(recorded)
        if not self._queue:
            raise AssertionError(f"No scripted response remaining for {method} {url}")
        next_item = self._queue.pop(0)
        if isinstance(next_item, BaseException):
            raise next_item
        if callable(next_item):
            return next_item(recorded)
        return next_item

    def close(self) -> None:
        self.closed = True


def json_response(
    payload: Any,
    *,
    status_code: int = 200,
    headers: Mapping[str, str] | None = None,
) -> HttpResponse:
    merged_headers = {"Content-Type": "application/json", "X-Request-Id": "req-test-123"}
    if headers:
        merged_headers.update(headers)
    return HttpResponse(
        status_code=status_code,
        headers=merged_headers,
        body=json.dumps(payload).encode("utf-8"),
    )


def envelope(
    data: Any,
    *,
    status_code: int = 200,
    request_id: str = "req-test-123",
    extra_meta: Mapping[str, Any] | None = None,
    headers: Mapping[str, str] | None = None,
) -> HttpResponse:
    meta: dict[str, Any] = {
        "request_id": request_id,
        "timestamp": "2026-12-29T00:00:00Z",
    }
    if extra_meta:
        meta.update(extra_meta)
    return json_response(
        {"data": data, "meta": meta},
        status_code=status_code,
        headers={"X-Request-Id": request_id, **dict(headers or {})},
    )


def paginated_envelope(
    items: list[dict[str, Any]],
    *,
    current_page: int = 1,
    per_page: int = 15,
    total: int | None = None,
    last_page: int = 1,
    request_id: str = "req-page-1",
) -> HttpResponse:
    computed_total = len(items) if total is None else total
    return envelope(
        items,
        request_id=request_id,
        extra_meta={
            "pagination": {
                "current_page": current_page,
                "per_page": per_page,
                "total": computed_total,
                "last_page": last_page,
                "from": 1 if items else None,
                "to": len(items) if items else None,
                "path": "https://api.example.test/api/v1/resource",
                "next_page_url": (
                    f"https://api.example.test/api/v1/resource?page={current_page + 1}"
                    if current_page < last_page
                    else None
                ),
                "prev_page_url": (
                    f"https://api.example.test/api/v1/resource?page={current_page - 1}"
                    if current_page > 1
                    else None
                ),
            }
        },
    )
