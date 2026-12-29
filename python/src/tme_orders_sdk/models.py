from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Generic, Literal, Mapping, TypedDict, TypeVar

T = TypeVar("T")

CatalogResourceName = Literal[
    "brands",
    "product-lines",
    "categories",
    "products",
    "product-variants",
    "variant-packagings",
    "warehouses",
    "settings",
    "organizations",
    "persons",
    "users",
    "addresses",
    "price-lists",
    "inventory-stocks",
    "inventory-movements",
    "activity-logs",
]

TemplateFormat = Literal["ndjson", "csv", "xlsx"]
SyncExecutionMode = Literal["none", "queue", "sync"]
SyncOperation = Literal["create", "update", "upsert", "delete"]
QueueActionName = Literal["restart_workers", "retry_failed", "flush_failed", "clear_queue"]


@dataclass(frozen=True, slots=True)
class PaginationMeta:
    """Pagination metadata parsed from ``meta.pagination`` in list responses."""

    current_page: int
    per_page: int
    total: int
    last_page: int
    from_item: int | None = None
    to_item: int | None = None
    path: str | None = None
    next_page_url: str | None = None
    prev_page_url: str | None = None

    @classmethod
    def from_dict(cls, payload: Mapping[str, Any]) -> PaginationMeta:
        """Build a :class:`PaginationMeta` instance from an API ``meta.pagination`` dict."""
        return cls(
            current_page=int(payload.get("current_page", 1)),
            per_page=int(payload.get("per_page", 15)),
            total=int(payload.get("total", 0)),
            last_page=int(payload.get("last_page", 1)),
            from_item=int(payload["from"]) if payload.get("from") is not None else None,
            to_item=int(payload["to"]) if payload.get("to") is not None else None,
            path=str(payload["path"]) if payload.get("path") is not None else None,
            next_page_url=(
                str(payload["next_page_url"]) if payload.get("next_page_url") is not None else None
            ),
            prev_page_url=(
                str(payload["prev_page_url"]) if payload.get("prev_page_url") is not None else None
            ),
        )


@dataclass(frozen=True, slots=True)
class ApiMeta:
    """Metadata attached to ``/api/v1`` responses from ``WrapApiResponse``."""

    request_id: str | None = None
    timestamp: str | None = None
    pagination: PaginationMeta | None = None
    raw: Mapping[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(
        cls,
        payload: Mapping[str, Any] | None,
        *,
        fallback_request_id: str | None = None,
    ) -> ApiMeta:
        """Build an :class:`ApiMeta` instance from an API ``meta`` dict."""
        if not payload:
            return cls(request_id=fallback_request_id, raw={})
        raw_pagination = payload.get("pagination")
        pagination = (
            PaginationMeta.from_dict(raw_pagination)
            if isinstance(raw_pagination, Mapping)
            else None
        )
        req_id = payload.get("request_id") or fallback_request_id
        ts = payload.get("timestamp")
        return cls(
            request_id=str(req_id) if req_id is not None else None,
            timestamp=str(ts) if ts is not None else None,
            pagination=pagination,
            raw=dict(payload),
        )


@dataclass(frozen=True, slots=True)
class ApiResponse(Generic[T]):
    """Unwrapped API envelope containing ``data`` alongside ``meta`` and HTTP status."""

    data: T
    meta: ApiMeta
    status_code: int
    headers: Mapping[str, str] = field(default_factory=dict)


class AuthTokenPayload(TypedDict, total=False):
    """Payload returned by ``POST /api/v1/auth/login`` and ``/auth/register``."""

    token_type: str
    token: str
    user: dict[str, Any]


class MediaUploadResult(TypedDict, total=False):
    """Payload returned by ``POST /api/v1/{resource}/{id}/image``."""

    disk: str
    path: str
    url: str
    record: dict[str, Any]


class HotSyncRow(TypedDict, total=False):
    """Canonical row envelope expected by ``POST /api/v1/sync/hot``."""

    object_type: str
    operation: str
    actions: list[str]
    object_data: dict[str, Any]


class CreateApiKeyResult(TypedDict, total=False):
    """Payload returned by ``POST /api/v1/api-keys`` (includes one-time ``plain_text_key``)."""

    id: int
    name: str
    description: str | None
    key_prefix: str
    scopes: list[str]
    rate_limit_per_minute: int
    is_active: bool
    expires_at: str | None
    revoked_at: str | None
    organization_id: int | None
    plain_text_key: str
