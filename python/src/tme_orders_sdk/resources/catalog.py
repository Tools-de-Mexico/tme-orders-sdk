from __future__ import annotations

import os
from typing import TYPE_CHECKING, Any, BinaryIO, Iterator, Mapping, Sequence

from tme_orders_sdk.models import MediaUploadResult
from tme_orders_sdk.pagination import Page
from tme_orders_sdk.resources.base import BaseResource, resolve_file_input

if TYPE_CHECKING:
    from tme_orders_sdk.client import TmeClient

PUBLIC_READ_RESOURCES: tuple[str, ...] = (
    "brands",
    "product-lines",
    "categories",
    "products",
    "product-variants",
    "variant-packagings",
    "warehouses",
    "settings",
)

ERP_RESOURCES: tuple[str, ...] = (
    "organizations",
    "persons",
    "users",
    "addresses",
    "price-lists",
    "inventory-stocks",
    "inventory-movements",
    "activity-logs",
)

MEDIA_ENABLED_RESOURCES: frozenset[str] = frozenset(
    {"brands", "products", "product-variants"}
)

ALL_CATALOG_RESOURCES: tuple[str, ...] = PUBLIC_READ_RESOURCES + ERP_RESOURCES


class CatalogEntityClient:
    """Ergonomic resource-bound wrapper around :class:`CatalogResource`."""

    def __init__(self, catalog: CatalogResource, resource: str) -> None:
        self._catalog = catalog
        self.resource = resource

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
        """Fetch a single paginated page for this resource."""
        return self._catalog.list(
            self.resource,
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
        """Lazily iterate over all records for this resource."""
        return self._catalog.iterate(
            self.resource,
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
        record_id: int | str,
        *,
        include: str | Sequence[str] | None = None,
        fields: str | Mapping[str, str | Sequence[str]] | None = None,
        extra_params: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Fetch a single record by primary key."""
        return self._catalog.get(
            self.resource,
            record_id,
            include=include,
            fields=fields,
            extra_params=extra_params,
        )

    def create(
        self,
        data: Mapping[str, Any],
        *,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """Create a new record for this resource."""
        return self._catalog.create(self.resource, data, idempotency_key=idempotency_key)

    def update(
        self,
        record_id: int | str,
        data: Mapping[str, Any],
    ) -> dict[str, Any]:
        """Update an existing record for this resource."""
        return self._catalog.update(self.resource, record_id, data)

    def delete(self, record_id: int | str) -> None:
        """Delete (soft-delete) a record for this resource."""
        self._catalog.delete(self.resource, record_id)

    def upload_image(
        self,
        record_id: int | str,
        file: str | os.PathLike[str] | bytes | BinaryIO,
        *,
        directory: str | None = None,
        naming_mode: str | None = None,
        overwrite: bool | None = None,
        filename: str | None = None,
        content_type: str | None = None,
        idempotency_key: str | None = None,
    ) -> MediaUploadResult:
        """Upload and attach an image to this resource (supported on brands, products, product-variants)."""
        return self._catalog.upload_image(
            self.resource,
            record_id,
            file,
            directory=directory,
            naming_mode=naming_mode,
            overwrite=overwrite,
            filename=filename,
            content_type=content_type,
            idempotency_key=idempotency_key,
        )


class CatalogResource(BaseResource):
    """Catalog, ERP master data, inventory, and activity log resource endpoints.

    Supports both dynamic dispatch (``client.catalog.list("products")``) and
    typed property wrappers (``client.catalog.products.list()``) across all 16
    catalog & ERP resources.
    """

    def __init__(self, client: TmeClient) -> None:
        super().__init__(client)
        self.brands = CatalogEntityClient(self, "brands")
        self.product_lines = CatalogEntityClient(self, "product-lines")
        self.categories = CatalogEntityClient(self, "categories")
        self.products = CatalogEntityClient(self, "products")
        self.product_variants = CatalogEntityClient(self, "product-variants")
        self.variant_packagings = CatalogEntityClient(self, "variant-packagings")
        self.warehouses = CatalogEntityClient(self, "warehouses")
        self.settings = CatalogEntityClient(self, "settings")
        self.organizations = CatalogEntityClient(self, "organizations")
        self.persons = CatalogEntityClient(self, "persons")
        self.users = CatalogEntityClient(self, "users")
        self.addresses = CatalogEntityClient(self, "addresses")
        self.price_lists = CatalogEntityClient(self, "price-lists")
        self.inventory_stocks = CatalogEntityClient(self, "inventory-stocks")
        self.inventory_movements = CatalogEntityClient(self, "inventory-movements")
        self.activity_logs = CatalogEntityClient(self, "activity-logs")

    @staticmethod
    def _validate_resource(resource: str) -> str:
        if resource not in ALL_CATALOG_RESOURCES:
            raise ValueError(
                f"Unknown catalog/ERP resource '{resource}'. Allowed: {', '.join(ALL_CATALOG_RESOURCES)}."
            )
        return resource

    def list(
        self,
        resource: str,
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
        """List paginated records for ``resource`` (``GET /api/v1/{resource}``)."""
        res = self._validate_resource(resource)
        return self._list_page(
            f"/{res}",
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
        resource: str,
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
        """Lazily iterate through all pages for ``resource``."""
        res = self._validate_resource(resource)
        return self._iterate_pages(
            f"/{res}",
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
        resource: str,
        record_id: int | str,
        *,
        include: str | Sequence[str] | None = None,
        fields: str | Mapping[str, str | Sequence[str]] | None = None,
        extra_params: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Fetch a single record from ``GET /api/v1/{resource}/{id}``."""
        res = self._validate_resource(resource)
        return self._get_record(
            f"/{res}/{record_id}",
            include=include,
            fields=fields,
            extra_params=extra_params,
        )

    def create(
        self,
        resource: str,
        data: Mapping[str, Any],
        *,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """Create a record via ``POST /api/v1/{resource}``."""
        res = self._validate_resource(resource)
        return self._create_record(f"/{res}", data, idempotency_key=idempotency_key)

    def update(
        self,
        resource: str,
        record_id: int | str,
        data: Mapping[str, Any],
    ) -> dict[str, Any]:
        """Update a record via ``PUT /api/v1/{resource}/{id}``."""
        res = self._validate_resource(resource)
        return self._update_record(f"/{res}/{record_id}", data)

    def delete(self, resource: str, record_id: int | str) -> None:
        """Delete a record via ``DELETE /api/v1/{resource}/{id}``."""
        res = self._validate_resource(resource)
        self._delete_record(f"/{res}/{record_id}")

    def upload_image(
        self,
        resource: str,
        record_id: int | str,
        file: str | os.PathLike[str] | bytes | BinaryIO,
        *,
        directory: str | None = None,
        naming_mode: str | None = None,
        overwrite: bool | None = None,
        filename: str | None = None,
        content_type: str | None = None,
        idempotency_key: str | None = None,
    ) -> MediaUploadResult:
        """Upload an image file via ``POST /api/v1/{resource}/{id}/image``.

        Supported resources: ``brands``, ``products``, ``product-variants``.
        Supported ``naming_mode`` values: ``"keep"``, ``"uuid"``, ``"slug"``.
        """
        res = self._validate_resource(resource)
        if res not in MEDIA_ENABLED_RESOURCES:
            raise ValueError(
                f"Resource '{res}' does not support image uploads. "
                f"Allowed: {', '.join(sorted(MEDIA_ENABLED_RESOURCES))}."
            )

        if naming_mode is not None and naming_mode not in {"keep", "uuid", "slug"}:
            raise ValueError("naming_mode must be one of: 'keep', 'uuid', 'slug'.")

        file_part = resolve_file_input(
            file,
            field_name="file",
            default_filename="image.webp",
            filename=filename,
            content_type=content_type,
        )
        form_fields: dict[str, str | None] = {}
        if directory is not None:
            form_fields["directory"] = directory
        if naming_mode is not None:
            form_fields["naming_mode"] = naming_mode
        if overwrite is not None:
            form_fields["overwrite"] = "1" if overwrite else "0"

        response = self._client.request_json(
            "POST",
            f"/{res}/{record_id}/image",
            form_fields=form_fields or None,
            files=[file_part],
            idempotency_key=idempotency_key,
        )
        return response.data  # type: ignore[return-value]
