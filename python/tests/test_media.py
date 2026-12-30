from __future__ import annotations

import unittest

from tests.fakes import RecordingTransport, envelope
from tme_orders_sdk import TmeClient


class MediaAndImageUploadTests(unittest.TestCase):
    def test_catalog_upload_image_forwards_directory_naming_mode_and_overwrite(self) -> None:
        transport = RecordingTransport(
            [
                envelope({"disk": "public", "path": "catalog/product-variants/byp/aals00.png", "url": "https://cdn/aals00.png", "record": {"id": 42}}),
            ]
        )
        client = TmeClient(base_url="https://api.example.test", api_key="tme_abc", transport=transport)

        result = client.catalog.product_variants.upload_image(
            42,
            b"\x89PNG\r\n\x1a\n",
            filename="aals00.png",
            directory="catalog/product-variants/byp",
            naming_mode="keep",
            overwrite=False,
        )

        self.assertEqual(result["path"], "catalog/product-variants/byp/aals00.png")
        req = transport.requests[0]
        self.assertEqual(req.method, "POST")
        self.assertEqual(req.url, "https://api.example.test/api/v1/product-variants/42/image")
        body = (req.body or b"").decode("utf-8", errors="replace")
        self.assertIn('name="directory"', body)
        self.assertIn("catalog/product-variants/byp", body)
        self.assertIn('name="naming_mode"', body)
        self.assertIn("keep", body)
        self.assertIn('name="overwrite"', body)
        self.assertIn("\r\n\r\n0\r\n", body)

        with self.assertRaises(ValueError):
            client.catalog.product_variants.upload_image(42, b"png", naming_mode="invalid")

    def test_media_resource_upload_metrics_cleanup_and_group_by_brand(self) -> None:
        transport = RecordingTransport(
            [
                envelope({"target_directory": "catalog/brands", "uploaded_count": 1}),
                envelope({"total_bytes": 1024, "slices": []}),
                envelope({"queued": True, "queue": "image-processing"}, status_code=202),
                envelope({"queued": True, "queue": "image-processing"}, status_code=202),
            ]
        )
        client = TmeClient(base_url="https://api.example.test", api_key="tme_abc", transport=transport)

        up = client.media.upload(
            b"\x89PNG\r\n\x1a\n",
            filename="brd-byp.png",
            target_resource="brands",
            naming_mode="keep",
            auto_attach=True,
        )
        self.assertEqual(up["uploaded_count"], 1)
        self.assertEqual(transport.requests[0].url, "https://api.example.test/api/v1/media/upload")
        up_body = (transport.requests[0].body or b"").decode("utf-8", errors="replace")
        self.assertIn('name="target_resource"', up_body)
        self.assertIn("brands", up_body)
        self.assertIn('name="auto_attach"', up_body)

        metrics = client.media.metrics()
        self.assertEqual(metrics["total_bytes"], 1024)
        self.assertEqual(transport.requests[1].method, "GET")
        self.assertEqual(transport.requests[1].url, "https://api.example.test/api/v1/media/metrics")

        cleanup = client.media.cleanup()
        self.assertTrue(cleanup["queued"])
        self.assertEqual(transport.requests[2].url, "https://api.example.test/api/v1/media/cleanup")

        grouped = client.media.group_by_brand()
        self.assertTrue(grouped["queued"])
        self.assertEqual(transport.requests[3].url, "https://api.example.test/api/v1/media/group-by-brand")
