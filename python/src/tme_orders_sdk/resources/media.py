from __future__ import annotations

import os
from typing import Any, BinaryIO, Sequence

from tme_orders_sdk.resources.base import BaseResource, resolve_file_input
from tme_orders_sdk.transport import MultipartFile


class MediaResource(BaseResource):
    """Media explorer, bulk upload, storage metrics, and maintenance endpoints (``/api/v1/media/*``)."""

    def upload(
        self,
        files: str | os.PathLike[str] | bytes | BinaryIO | Sequence[str | os.PathLike[str] | bytes | BinaryIO],
        *,
        directory: str | None = None,
        target_resource: str | None = None,
        naming_mode: str | None = None,
        prefix: str | None = None,
        extract_zips: bool | None = None,
        auto_attach: bool | None = None,
        filename: str | None = None,
        content_type: str | None = None,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """Upload one or more images or ZIP archives via ``POST /api/v1/media/upload``."""
        if isinstance(files, (str, os.PathLike, bytes)) or hasattr(files, "read"):
            file_parts: list[MultipartFile] = [
                resolve_file_input(
                    files,  # type: ignore[arg-type]
                    field_name="file",
                    default_filename="upload.bin",
                    filename=filename,
                    content_type=content_type,
                )
            ]
        else:
            file_parts = [
                resolve_file_input(
                    item,
                    field_name="files[]",
                    default_filename=f"upload-{idx + 1}.bin",
                )
                for idx, item in enumerate(files)
            ]
            if not file_parts:
                raise ValueError("At least one file must be provided to media.upload().")

        form_fields: dict[str, str | None] = {}
        if directory is not None:
            form_fields["directory"] = directory
        if target_resource is not None:
            form_fields["target_resource"] = target_resource
        if naming_mode is not None:
            form_fields["naming_mode"] = naming_mode
        if prefix is not None:
            form_fields["prefix"] = prefix
        if extract_zips is not None:
            form_fields["extract_zips"] = "1" if extract_zips else "0"
        if auto_attach is not None:
            form_fields["auto_attach"] = "1" if auto_attach else "0"

        response = self._client.request_json(
            "POST",
            "/media/upload",
            form_fields=form_fields or None,
            files=file_parts,
            idempotency_key=idempotency_key,
        )
        return response.data  # type: ignore[return-value]

    def metrics(self) -> dict[str, Any]:
        """Fetch storage usage metrics via ``GET /api/v1/media/metrics``."""
        response = self._client.request_json("GET", "/media/metrics")
        return response.data  # type: ignore[return-value]

    def cleanup(self, *, idempotency_key: str | None = None) -> dict[str, Any]:
        """Dispatch unlinked media cleanup job via ``POST /api/v1/media/cleanup``."""
        response = self._client.request_json(
            "POST",
            "/media/cleanup",
            idempotency_key=idempotency_key,
        )
        return response.data  # type: ignore[return-value]

    def group_by_brand(self, *, idempotency_key: str | None = None) -> dict[str, Any]:
        """Dispatch brand media grouping job via ``POST /api/v1/media/group-by-brand``."""
        response = self._client.request_json(
            "POST",
            "/media/group-by-brand",
            idempotency_key=idempotency_key,
        )
        return response.data  # type: ignore[return-value]
