from __future__ import annotations

from typing import Any, Iterator, Mapping, Sequence

from tme_orders_sdk.pagination import Page
from tme_orders_sdk.resources.base import BaseResource


class OrdersResource(BaseResource):
    """Order CRUD, order workflow/hierarchy actions, and order line items."""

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
        """List paginated orders (``GET /api/v1/orders``)."""
        return self._list_page(
            "/orders",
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
        """Lazily iterate across all orders matching the query."""
        return self._iterate_pages(
            "/orders",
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
        order_id: int | str,
        *,
        include: str | Sequence[str] | None = None,
        fields: str | Mapping[str, str | Sequence[str]] | None = None,
        extra_params: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Fetch a single order (``GET /api/v1/orders/{order}``)."""
        return self._get_record(
            f"/orders/{order_id}",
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
        """Create a new order (``POST /api/v1/orders``)."""
        return self._create_record("/orders", data, idempotency_key=idempotency_key)

    def update(self, order_id: int | str, data: Mapping[str, Any]) -> dict[str, Any]:
        """Update an editable order (``PUT /api/v1/orders/{order}``)."""
        return self._update_record(f"/orders/{order_id}", data)

    def delete(self, order_id: int | str) -> None:
        """Delete an editable order (``DELETE /api/v1/orders/{order}``)."""
        self._delete_record(f"/orders/{order_id}")

    def duplicate(
        self,
        order_id: int | str,
        *,
        order_type: str | None = None,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """Duplicate an order into a new draft order (``POST /api/v1/orders/{order}/duplicate``)."""
        payload: dict[str, Any] = {}
        if order_type is not None:
            payload["order_type"] = order_type
        response = self._client.request_json(
            "POST",
            f"/orders/{order_id}/duplicate",
            json_body=payload,
            idempotency_key=idempotency_key,
        )
        return dict(response.data)

    def create_child(
        self,
        order_id: int | str,
        *,
        order_type: str,
        copy_items: bool = True,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """Create a hierarchical child order from ``order_id`` (``POST /api/v1/orders/{order}/children``)."""
        response = self._client.request_json(
            "POST",
            f"/orders/{order_id}/children",
            json_body={"order_type": order_type, "copy_items": copy_items},
            idempotency_key=idempotency_key,
        )
        return dict(response.data)

    def transition(
        self,
        order_id: int | str,
        *,
        order_status: str,
        reason: str | None = None,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """Transition an order's workflow status (``POST /api/v1/orders/{order}/transition``)."""
        payload: dict[str, Any] = {"order_status": order_status}
        if reason is not None:
            payload["reason"] = reason
        response = self._client.request_json(
            "POST",
            f"/orders/{order_id}/transition",
            json_body=payload,
            idempotency_key=idempotency_key,
        )
        return dict(response.data)

    def add_item(
        self,
        order_id: int | str,
        *,
        product_variant_id: int,
        ordered_quantity: int = 1,
        product_variant_packaging_id: int | None = None,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """Add or increment a line item on an editable order (``POST /api/v1/orders/{order}/items``)."""
        payload: dict[str, Any] = {
            "product_variant_id": product_variant_id,
            "ordered_quantity": ordered_quantity,
        }
        if product_variant_packaging_id is not None:
            payload["product_variant_packaging_id"] = product_variant_packaging_id
        response = self._client.request_json(
            "POST",
            f"/orders/{order_id}/items",
            json_body=payload,
            idempotency_key=idempotency_key,
        )
        return dict(response.data)

    def list_items(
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
        """List paginated order line items (``GET /api/v1/order-items``)."""
        return self._list_page(
            "/order-items",
            page=page,
            per_page=per_page,
            filters=filters,
            search=search,
            sort=sort,
            include=include,
            fields=fields,
            extra_params=extra_params,
        )

    def iterate_items(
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
        """Lazily iterate over order line items."""
        return self._iterate_pages(
            "/order-items",
            start_page=start_page,
            per_page=per_page,
            filters=filters,
            search=search,
            sort=sort,
            include=include,
            fields=fields,
            extra_params=extra_params,
        )

    def get_item(
        self,
        item_id: int | str,
        *,
        include: str | Sequence[str] | None = None,
        fields: str | Mapping[str, str | Sequence[str]] | None = None,
        extra_params: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Fetch a single order line item (``GET /api/v1/order-items/{id}``)."""
        return self._get_record(
            f"/order-items/{item_id}",
            include=include,
            fields=fields,
            extra_params=extra_params,
        )

    def create_item(
        self,
        data: Mapping[str, Any],
        *,
        idempotency_key: str | None = None,
    ) -> dict[str, Any]:
        """Create an order line item (``POST /api/v1/order-items``)."""
        return self._create_record("/order-items", data, idempotency_key=idempotency_key)

    def update_item(self, item_id: int | str, data: Mapping[str, Any]) -> dict[str, Any]:
        """Update an order line item (``PUT /api/v1/order-items/{id}``)."""
        return self._update_record(f"/order-items/{item_id}", data)

    def delete_item(self, item_id: int | str) -> None:
        """Delete an order line item (``DELETE /api/v1/order-items/{id}``)."""
        self._delete_record(f"/order-items/{item_id}")
