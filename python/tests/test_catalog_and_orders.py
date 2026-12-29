from __future__ import annotations

import io
import json
import tempfile
import unittest
from pathlib import Path

from tests.fakes import RecordingTransport, envelope, paginated_envelope
from tme_orders_sdk import TmeClient
from tme_orders_sdk.resources.catalog import ALL_CATALOG_RESOURCES


class CatalogAndOrdersTests(unittest.TestCase):
    def test_all_catalog_and_erp_resources_supported(self) -> None:
        self.assertEqual(len(ALL_CATALOG_RESOURCES), 16)
        responses = [paginated_envelope([{"id": idx + 1}]) for idx in range(len(ALL_CATALOG_RESOURCES))]
        transport = RecordingTransport(responses)
        client = TmeClient(base_url="https://api.example.test", api_key="tme_abc", transport=transport)

        for idx, resource_name in enumerate(ALL_CATALOG_RESOURCES):
            page = client.catalog.list(resource_name)
            self.assertEqual(page.items, [{"id": idx + 1}])
            self.assertEqual(transport.requests[idx].url, f"https://api.example.test/api/v1/{resource_name}")

        # Verify ergonomic property wrappers match exact wire names
        self.assertEqual(client.catalog.product_lines.resource, "product-lines")
        self.assertEqual(client.catalog.product_variants.resource, "product-variants")
        self.assertEqual(client.catalog.variant_packagings.resource, "variant-packagings")
        self.assertEqual(client.catalog.price_lists.resource, "price-lists")
        self.assertEqual(client.catalog.inventory_stocks.resource, "inventory-stocks")
        self.assertEqual(client.catalog.inventory_movements.resource, "inventory-movements")
        self.assertEqual(client.catalog.activity_logs.resource, "activity-logs")

        with self.assertRaises(ValueError):
            client.catalog.list("unknown-resource")

    def test_query_pipeline_encoding_and_lazy_pagination(self) -> None:
        transport = RecordingTransport(
            [
                paginated_envelope([{"id": 1}, {"id": 2}], current_page=1, per_page=2, total=3, last_page=2),
                paginated_envelope([{"id": 3}], current_page=2, per_page=2, total=3, last_page=2),
            ]
        )
        client = TmeClient(base_url="https://api.example.test", api_key="tme_abc", transport=transport)

        collected = list(
            client.catalog.products.iterate(
                per_page=2,
                filters={"is_active": True, "brand_id": [4, 5]},
                search="drill",
                sort=["position", "-id"],
                include=["brand", "variants.packagings"],
                fields={"products": ["id", "name"], "brand": "id,name"},
            )
        )
        self.assertEqual([item["id"] for item in collected], [1, 2, 3])
        first_url = transport.requests[0].url
        self.assertIn("page=1", first_url)
        self.assertIn("per_page=2", first_url)
        self.assertIn("filter%5Bis_active%5D=true", first_url)
        self.assertIn("filter%5Bbrand_id%5D=4%2C5", first_url)
        self.assertIn("search=drill", first_url)
        self.assertIn("sort=position%2C-id", first_url)
        self.assertIn("include=brand%2Cvariants.packagings", first_url)
        self.assertIn("fields%5Bproducts%5D=id%2Cname", first_url)
        self.assertIn("fields%5Bbrand%5D=id%2Cname", first_url)
        self.assertIn("page=2", transport.requests[1].url)

    def test_catalog_crud_and_image_uploads(self) -> None:
        transport = RecordingTransport(
            [
                envelope({"id": 10, "name": "Grinder"}),
                envelope({"id": 11, "name": "New Grinder"}, status_code=201),
                envelope({"id": 11, "name": "Updated Grinder"}),
                envelope(None, status_code=204),
                envelope({"disk": "public", "path": "catalog/products/a.webp"}),
                envelope({"disk": "public", "path": "catalog/brands/b.webp"}),
                envelope({"disk": "public", "path": "catalog/product-variants/c.webp"}),
            ]
        )
        client = TmeClient(base_url="https://api.example.test", api_key="tme_abc", transport=transport)

        item = client.catalog.products.get(10, include="brand")
        self.assertEqual(item["name"], "Grinder")

        created = client.catalog.products.create({"name": "New Grinder"})
        self.assertEqual(created["id"], 11)

        updated = client.catalog.products.update(11, {"name": "Updated Grinder"})
        self.assertEqual(updated["name"], "Updated Grinder")

        client.catalog.products.delete(11)
        self.assertEqual(transport.requests[3].method, "DELETE")

        # Bytes upload
        client.catalog.products.upload_image(10, b"imgbytes", filename="prod.webp")
        self.assertIn(b'filename="prod.webp"', transport.requests[4].body)  # type: ignore[arg-type]

        # Path upload
        with tempfile.TemporaryDirectory() as tmpdir:
            img_path = Path(tmpdir) / "brand.webp"
            img_path.write_bytes(b"BRANDWEBP")
            client.catalog.brands.upload_image(3, img_path)
        self.assertIn(b"BRANDWEBP", transport.requests[5].body)  # type: ignore[arg-type]

        # Stream upload
        stream = io.BytesIO(b"VARWEBP")
        client.catalog.product_variants.upload_image(9, stream, filename="var.webp")
        self.assertIn(b"VARWEBP", transport.requests[6].body)  # type: ignore[arg-type]

        with self.assertRaises(ValueError):
            client.catalog.categories.upload_image(1, b"nope")

    def test_orders_and_order_items_endpoints(self) -> None:
        transport = RecordingTransport(
            [
                paginated_envelope([{"id": 100, "order_number": "SO-00001"}]),
                envelope({"id": 100, "order_number": "SO-00001"}),
                envelope({"id": 101, "order_type": "sales_order"}, status_code=201),
                envelope({"id": 101, "notes": "Urgent"}),
                envelope({"id": 102, "order_type": "quote"}, status_code=201),
                envelope({"id": 103, "related_order_id": 101, "order_type": "shipping_order"}, status_code=201),
                envelope({"id": 101, "order_status": "submitted"}),
                envelope({"id": 501, "order_id": 101, "position": 1}, status_code=201),
                envelope(None, status_code=204),
                paginated_envelope([{"id": 501, "position": 1}]),
                envelope({"id": 501, "position": 1}),
                envelope({"id": 502, "position": 2}, status_code=201),
                envelope({"id": 502, "ordered_quantity": 4}),
                envelope(None, status_code=204),
            ]
        )
        client = TmeClient(base_url="https://api.example.test", api_key="tme_abc", transport=transport)

        orders_page = client.orders.list(filters={"order_status": "draft"})
        self.assertEqual(orders_page.items[0]["order_number"], "SO-00001")

        self.assertEqual(client.orders.get(100)["id"], 100)
        self.assertEqual(client.orders.create({"order_type": "sales_order"}, idempotency_key="ord-1")["id"], 101)
        self.assertEqual(client.orders.update(101, {"notes": "Urgent"})["notes"], "Urgent")

        dup = client.orders.duplicate(101, order_type="quote")
        self.assertEqual(dup["id"], 102)
        self.assertEqual(transport.requests[4].url, "https://api.example.test/api/v1/orders/101/duplicate")

        child = client.orders.create_child(101, order_type="shipping_order", copy_items=False)
        self.assertEqual(child["related_order_id"], 101)
        self.assertEqual(
            json.loads(transport.requests[5].body.decode("utf-8")),  # type: ignore[union-attr]
            {"order_type": "shipping_order", "copy_items": False},
        )

        moved = client.orders.transition(101, order_status="submitted", reason="Ready")
        self.assertEqual(moved["order_status"], "submitted")
        self.assertEqual(transport.requests[6].url, "https://api.example.test/api/v1/orders/101/transition")

        added = client.orders.add_item(101, product_variant_id=42, ordered_quantity=2, product_variant_packaging_id=7)
        self.assertEqual(added["id"], 501)
        self.assertEqual(transport.requests[7].url, "https://api.example.test/api/v1/orders/101/items")

        client.orders.delete(101)
        self.assertEqual(transport.requests[8].method, "DELETE")

        # order-items
        items_page = client.orders.list_items(filters={"order_id": 101})
        self.assertEqual(items_page.items[0]["position"], 1)
        self.assertEqual(client.orders.get_item(501)["id"], 501)
        self.assertEqual(client.orders.create_item({"order_id": 101, "product_variant_id": 42})["position"], 2)
        self.assertEqual(client.orders.update_item(502, {"ordered_quantity": 4})["ordered_quantity"], 4)
        client.orders.delete_item(502)
        self.assertEqual(transport.requests[13].url, "https://api.example.test/api/v1/order-items/502")


if __name__ == "__main__":
    unittest.main()
