from __future__ import annotations

import os
from typing import Any, BinaryIO, Iterator, Mapping, Sequence

from tme_orders_sdk.models import (
    HotSyncRow,
    QueueActionName,
    SyncExecutionMode,
    TemplateFormat,
)
from tme_orders_sdk.pagination import Page
from tme_orders_sdk.resources.base import BaseResource, resolve_file_input


class SyncResource(BaseResource):
    """Bulk sync templates, file/hot ingest, sync runs, sync run items, and queue controls."""

    def download_template(
        self,
        resource: str,
        file_format: TemplateFormat = "ndjson",
    ) -> bytes:
        """Download a ready-to-use seeding template as raw binary bytes.

        Endpoint: ``GET /api/v1/sync/templates/{resource}/{format}``.

        Note:
            Returns raw binary file bytes directly without JSON envelope
            unwrapping so ``ndjson``, ``csv``, and ``xlsx`` templates remain intact.
        """
        raw_bytes, _ = self._client.request_bytes("GET", f"/sync/templates/{resource}/{file_format}")
        return raw_bytes

    def import_file(
        self,
        file: str | os.PathLike[str] | bytes | BinaryIO,
        *,
        source: str,
        file_format: TemplateFormat | None = None,
        entity: str | None = None,
        mode: SyncExecutionMode | None = None,
        filename: str | None = None,
        content_type: str | None = None,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """Upload an NDJSON, XLSX, or CSV import file to create/execute a ``SyncRun``.

        Endpoint: ``POST /api/v1/sync/import``.
        """
        default_ext = file_format or "ndjson"
        file_part = resolve_file_input(
            file,
            field_name="file",
            default_filename=f"import.{default_ext}",
            filename=filename,
            content_type=content_type,
        )
        form_fields: dict[str, str | None] = {
            "source": source,
            "format": file_format,
            "entity": entity,
            "mode": mode,
        }
        response = self._client.request_json(
            "POST",
            "/sync/import",
            form_fields=form_fields,
            files=[file_part],
            idempotency_key=idempotency_key,
        )
        return dict(response.data)

    def hot_sync(
        self,
        *,
        source: str,
        rows: Sequence[HotSyncRow | Mapping[str, Any]],
        mode: SyncExecutionMode | None = None,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """Submit canonical hot-sync row envelopes (``POST /api/v1/sync/hot``).

        Each row must specify ``object_type``, ``operation``, and ``object_data``
        (plus optional ``actions``).
        """
        payload: dict[str, Any] = {
            "source": source,
            "rows": [dict(row) for row in rows],
        }
        if mode is not None:
            payload["mode"] = mode
        response = self._client.request_json(
            "POST",
            "/sync/hot",
            json_body=payload,
            idempotency_key=idempotency_key,
        )
        return dict(response.data)

    def list_runs(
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
        """List paginated sync runs (``GET /api/v1/sync-runs``)."""
        return self._list_page(
            "/sync-runs",
            page=page,
            per_page=per_page,
            filters=filters,
            search=search,
            sort=sort,
            include=include,
            fields=fields,
            extra_params=extra_params,
        )

    def iterate_runs(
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
        """Lazily iterate over sync runs."""
        return self._iterate_pages(
            "/sync-runs",
            start_page=start_page,
            per_page=per_page,
            filters=filters,
            search=search,
            sort=sort,
            include=include,
            fields=fields,
            extra_params=extra_params,
        )

    def get_run(
        self,
        sync_run_id: int | str,
        *,
        include: str | Sequence[str] | None = None,
        fields: str | Mapping[str, str | Sequence[str]] | None = None,
        extra_params: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Fetch a single sync run (``GET /api/v1/sync-runs/{id}``)."""
        return self._get_record(
            f"/sync-runs/{sync_run_id}",
            include=include,
            fields=fields,
            extra_params=extra_params,
        )

    def dispatch_run(
        self,
        sync_run_id: int | str,
        *,
        mode: SyncExecutionMode | None = None,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """Dispatch a pending/failed/cancelled sync run (``POST /api/v1/sync/runs/{id}/dispatch``)."""
        payload: dict[str, Any] = {}
        if mode is not None:
            payload["mode"] = mode
        response = self._client.request_json(
            "POST",
            f"/sync/runs/{sync_run_id}/dispatch",
            json_body=payload,
            idempotency_key=idempotency_key,
        )
        return dict(response.data)

    def cancel_run(
        self,
        sync_run_id: int | str,
        *,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """Cancel a pending, queued, or processing sync run (``POST /api/v1/sync/runs/{id}/cancel``)."""
        response = self._client.request_json(
            "POST",
            f"/sync/runs/{sync_run_id}/cancel",
            idempotency_key=idempotency_key,
        )
        return dict(response.data)

    def list_run_items(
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
        """List paginated sync run item logs (``GET /api/v1/sync-run-items``)."""
        return self._list_page(
            "/sync-run-items",
            page=page,
            per_page=per_page,
            filters=filters,
            search=search,
            sort=sort,
            include=include,
            fields=fields,
            extra_params=extra_params,
        )

    def iterate_run_items(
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
        """Lazily iterate over sync run items."""
        return self._iterate_pages(
            "/sync-run-items",
            start_page=start_page,
            per_page=per_page,
            filters=filters,
            search=search,
            sort=sort,
            include=include,
            fields=fields,
            extra_params=extra_params,
        )

    def get_run_item(
        self,
        item_id: int | str,
        *,
        include: str | Sequence[str] | None = None,
        fields: str | Mapping[str, str | Sequence[str]] | None = None,
        extra_params: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Fetch a single sync run item (``GET /api/v1/sync-run-items/{id}``)."""
        return self._get_record(
            f"/sync-run-items/{item_id}",
            include=include,
            fields=fields,
            extra_params=extra_params,
        )

    def get_queues(self) -> dict[str, Any]:
        """Inspect sync queue depths, failed jobs, and sync run counts (``GET /api/v1/sync/queues``)."""
        response = self._client.request_json("GET", "/sync/queues")
        return dict(response.data)

    def queue_action(
        self,
        action: QueueActionName | str,
        *,
        queue: str | None = None,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """Execute an administrative queue control action (``POST /api/v1/sync/queues/action``)."""
        payload: dict[str, Any] = {"action": action}
        if queue is not None:
            payload["queue"] = queue
        response = self._client.request_json(
            "POST",
            "/sync/queues/action",
            json_body=payload,
            idempotency_key=idempotency_key,
        )
        return dict(response.data)
