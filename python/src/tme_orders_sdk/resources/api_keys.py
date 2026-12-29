from __future__ import annotations

from typing import Any, Iterator, Mapping, Sequence

from tme_orders_sdk.models import CreateApiKeyResult
from tme_orders_sdk.pagination import Page
from tme_orders_sdk.resources.base import BaseResource


class ApiKeysResource(BaseResource):
    """Scoped, rate-limited API key lifecycle endpoints (``/api/v1/api-keys``)."""

    def list(
        self,
        *,
        page: int | None = None,
        per_page: int | None = None,
        filters: Mapping[str, Any] | None = None,
        search: str | None = None,
        sort: str | Sequence[str] | None = None,
        include: str | Sequence[str] | None = None,
        fields: str | Mapping[str, str | Sequence[str]] | None = None,
        extra_params: Mapping[str, Any] | None = None,
    ) -> Page[dict[str, Any]]:
        """List paginated API keys (``GET /api/v1/api-keys``)."""
        return self._list_page(
            "/api-keys",
            page=page,
            per_page=per_page,
            filters=filters,
            search=search,
            sort=sort,
            include=include,
            fields=fields,
            extra_params=extra_params,
        )

    def iterate(
        self,
        *,
        start_page: int = 1,
        per_page: int | None = None,
        filters: Mapping[str, Any] | None = None,
        search: str | None = None,
        sort: str | Sequence[str] | None = None,
        include: str | Sequence[str] | None = None,
        fields: str | Mapping[str, str | Sequence[str]] | None = None,
        extra_params: Mapping[str, Any] | None = None,
    ) -> Iterator[dict[str, Any]]:
        """Lazily iterate over API keys."""
        return self._iterate_pages(
            "/api-keys",
            start_page=start_page,
            per_page=per_page,
            filters=filters,
            search=search,
            sort=sort,
            include=include,
            fields=fields,
            extra_params=extra_params,
        )

    def get(
        self,
        api_key_id: int | str,
        *,
        include: str | Sequence[str] | None = None,
        fields: str | Mapping[str, str | Sequence[str]] | None = None,
        extra_params: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Fetch a single API key record (``GET /api/v1/api-keys/{id}``)."""
        return self._get_record(
            f"/api-keys/{api_key_id}",
            include=include,
            fields=fields,
            extra_params=extra_params,
        )

    def create(
        self,
        *,
        name: str,
        scopes: Sequence[str],
        description: str | None = None,
        rate_limit_per_minute: int = 60,
        is_active: bool = True,
        expires_at: str | None = None,
        organization_id: int | None = None,
        idempotency_key: str | None = None,
    ) -> CreateApiKeyResult:
        """Create a new API key (``POST /api/v1/api-keys``).

        Note:
            The returned dictionary includes ``plain_text_key`` once on creation.
            Store it securely immediately; it cannot be retrieved again.
        """
        payload: dict[str, Any] = {
            "name": name,
            "scopes": list(scopes),
            "rate_limit_per_minute": rate_limit_per_minute,
            "is_active": is_active,
        }
        if description is not None:
            payload["description"] = description
        if expires_at is not None:
            payload["expires_at"] = expires_at
        if organization_id is not None:
            payload["organization_id"] = organization_id

        response = self._client.request_json(
            "POST",
            "/api-keys",
            json_body=payload,
            idempotency_key=idempotency_key,
        )
        return response.data  # type: ignore[return-value]

    def update(self, api_key_id: int | str, data: Mapping[str, Any]) -> dict[str, Any]:
        """Update an API key's metadata, scopes, or rate limit (``PUT /api/v1/api-keys/{id}``)."""
        return self._update_record(f"/api-keys/{api_key_id}", data)

    def revoke(
        self,
        api_key_id: int | str,
        *,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """Revoke an API key immediately (``POST /api/v1/api-keys/{id}/revoke``)."""
        response = self._client.request_json(
            "POST",
            f"/api-keys/{api_key_id}/revoke",
            idempotency_key=idempotency_key,
        )
        return dict(response.data)

    def delete(self, api_key_id: int | str) -> None:
        """Soft-delete an API key record (``DELETE /api/v1/api-keys/{id}``)."""
        self._delete_record(f"/api-keys/{api_key_id}")
