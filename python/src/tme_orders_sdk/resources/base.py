from __future__ import annotations

import os
from pathlib import Path
from typing import TYPE_CHECKING, Any, BinaryIO, Iterator, Mapping, Sequence

from tme_orders_sdk.models import ApiMeta, PaginationMeta
from tme_orders_sdk.pagination import Page, paginate
from tme_orders_sdk.transport import MultipartFile, guess_content_type

if TYPE_CHECKING:
    from tme_orders_sdk.client import TmeClient


def resolve_file_input(
    file: str | os.PathLike[str] | bytes | BinaryIO,
    *,
    field_name: str,
    default_filename: str,
    filename: str | None = None,
    content_type: str | None = None,
) -> MultipartFile:
    """Convert a path, bytes buffer, or binary stream into a :class:`MultipartFile`."""
    resolved_filename = filename
    if isinstance(file, (str, os.PathLike)):
        path_obj = Path(file)
        if resolved_filename is None:
            resolved_filename = path_obj.name
        content = path_obj.read_bytes()
    elif isinstance(file, (bytes, bytearray)):
        content = bytes(file)
        if resolved_filename is None:
            resolved_filename = default_filename
    elif hasattr(file, "read"):
        raw = file.read()
        if isinstance(raw, str):
            content = raw.encode("utf-8")
        else:
            content = bytes(raw)
        if resolved_filename is None:
            stream_name = getattr(file, "name", None)
            resolved_filename = Path(stream_name).name if isinstance(stream_name, str) else default_filename
    else:
        raise TypeError("file must be a path, bytes, or readable binary stream.")

    resolved_content_type = content_type or guess_content_type(resolved_filename)
    return MultipartFile(
        field_name=field_name,
        filename=resolved_filename,
        content=content,
        content_type=resolved_content_type,
    )


class BaseResource:
    """Shared helper methods for resource modules."""

    def __init__(self, client: TmeClient) -> None:
        self._client = client

    @staticmethod
    def _build_list_params(
        *,
        page: int | None = None,
        per_page: int | None = None,
        filters: Mapping[str, Any] | None = None,
        search: str | None = None,
        sort: str | Sequence[str] | None = None,
        include: str | Sequence[str] | None = None,
        fields: str | Mapping[str, str | Sequence[str]] | None = None,
        extra_params: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {}
        if page is not None:
            params["page"] = page
        if per_page is not None:
            params["per_page"] = per_page
        if filters:
            params["filter"] = dict(filters)
        if search is not None:
            params["search"] = search
        if sort is not None:
            params["sort"] = sort
        if include is not None:
            params["include"] = include
        if fields is not None:
            params["fields"] = fields
        if extra_params:
            params.update(extra_params)
        return params

    @staticmethod
    def _build_show_params(
        *,
        include: str | Sequence[str] | None = None,
        fields: str | Mapping[str, str | Sequence[str]] | None = None,
        extra_params: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {}
        if include is not None:
            params["include"] = include
        if fields is not None:
            params["fields"] = fields
        if extra_params:
            params.update(extra_params)
        return params

    def _list_page(
        self,
        path: str,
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
        params = self._build_list_params(
            page=page,
            per_page=per_page,
            filters=filters,
            search=search,
            sort=sort,
            include=include,
            fields=fields,
            extra_params=extra_params,
        )
        response = self._client.request_json("GET", path, params=params)
        items = list(response.data) if isinstance(response.data, list) else []
        pagination = response.meta.pagination or PaginationMeta(
            current_page=page or 1,
            per_page=per_page or len(items) or 15,
            total=len(items),
            last_page=page or 1,
        )
        meta: ApiMeta = response.meta
        return Page(items=items, pagination=pagination, meta=meta)

    def _iterate_pages(
        self,
        path: str,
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
        return paginate(
            lambda page_num: self._list_page(
                path,
                page=page_num,
                per_page=per_page,
                filters=filters,
                search=search,
                sort=sort,
                include=include,
                fields=fields,
                extra_params=extra_params,
            ),
            start_page=start_page,
        )

    def _get_record(
        self,
        path: str,
        *,
        include: str | Sequence[str] | None = None,
        fields: str | Mapping[str, str | Sequence[str]] | None = None,
        extra_params: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        params = self._build_show_params(include=include, fields=fields, extra_params=extra_params)
        response = self._client.request_json("GET", path, params=params)
        return dict(response.data) if isinstance(response.data, Mapping) else response.data  # type: ignore[return-value]

    def _create_record(
        self,
        path: str,
        data: Mapping[str, Any],
        *,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        response = self._client.request_json(
            "POST",
            path,
            json_body=dict(data),
            idempotency_key=idempotency_key,
        )
        return dict(response.data) if isinstance(response.data, Mapping) else response.data  # type: ignore[return-value]

    def _update_record(
        self,
        path: str,
        data: Mapping[str, Any],
    ) -> dict[str, Any]:
        response = self._client.request_json("PUT", path, json_body=dict(data))
        return dict(response.data) if isinstance(response.data, Mapping) else response.data  # type: ignore[return-value]

    def _delete_record(self, path: str) -> None:
        self._client.request_json("DELETE", path)
