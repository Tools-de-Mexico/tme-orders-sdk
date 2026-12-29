from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from tests.fakes import RecordingTransport, envelope, paginated_envelope
from tme_orders_sdk import HttpResponse, TmeClient


class SyncResourceTests(unittest.TestCase):
    def test_download_template_returns_raw_bytes_without_json_unwrap(self) -> None:
        raw_xlsx = b"PK\x03\x04binary-xlsx-payload"
        raw_ndjson = b'{"object_type":"products","operation":"upsert","object_data":{"identifier":"p1"}}\n'
        transport = RecordingTransport(
            [
                HttpResponse(status_code=200, headers={"Content-Type": "application/x-ndjson"}, body=raw_ndjson),
                HttpResponse(
                    status_code=200,
                    headers={"Content-Type": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"},
                    body=raw_xlsx,
                ),
            ]
        )
        client = TmeClient(base_url="https://api.example.test", api_key="tme_sync", transport=transport)

        ndjson_bytes = client.sync.download_template("products", "ndjson")
        self.assertEqual(ndjson_bytes, raw_ndjson)
        self.assertEqual(
            transport.requests[0].url,
            "https://api.example.test/api/v1/sync/templates/products/ndjson",
        )

        xlsx_bytes = client.sync.download_template("categories", "xlsx")
        self.assertEqual(xlsx_bytes, raw_xlsx)
        self.assertEqual(
            transport.requests[1].url,
            "https://api.example.test/api/v1/sync/templates/categories/xlsx",
        )

    def test_import_hot_sync_runs_and_queues(self) -> None:
        transport = RecordingTransport(
            [
                envelope({"id": 20, "status": "queued"}, status_code=202),
                envelope({"id": 21, "status": "completed"}, status_code=200),
                paginated_envelope([{"id": 20, "status": "queued"}]),
                envelope({"id": 20, "status": "queued"}),
                envelope({"id": 20, "status": "queued"}, status_code=202),
                envelope({"id": 20, "status": "cancelled"}),
                paginated_envelope([{"id": 900, "sync_run_id": 20, "status": "applied"}]),
                envelope({"id": 900, "sync_run_id": 20, "status": "applied"}),
                envelope({"queues": {"default": 0}, "failed_jobs": 0}),
                envelope({"action": "retry_failed", "affected": 2, "summary": {"failed_jobs": 0}}),
            ]
        )
        client = TmeClient(base_url="https://api.example.test", api_key="tme_sync", transport=transport)

        with tempfile.TemporaryDirectory() as tmpdir:
            ndjson_path = Path(tmpdir) / "brands.ndjson"
            ndjson_path.write_text('{"object_type":"brands","operation":"upsert","object_data":{"identifier":"makita"}}\n')
            run = client.sync.import_file(
                ndjson_path,
                source="erp",
                file_format="ndjson",
                entity="brands",
                mode="queue",
            )
        self.assertEqual(run["id"], 20)
        import_body = transport.requests[0].body or b""
        self.assertIn(b'name="source"\r\n\r\nerp\r\n', import_body)
        self.assertIn(b'name="mode"\r\n\r\nqueue\r\n', import_body)
        self.assertIn(b'filename="brands.ndjson"', import_body)

        hot = client.sync.hot_sync(
            source="erp",
            mode="sync",
            rows=[
                {
                    "object_type": "categories",
                    "operation": "upsert",
                    "object_data": {"identifier": "drills", "name": "Drills", "position": 1},
                }
            ],
        )
        self.assertEqual(hot["status"], "completed")
        self.assertEqual(
            json.loads(transport.requests[1].body.decode("utf-8"))["source"],  # type: ignore[union-attr]
            "erp",
        )

        self.assertEqual(client.sync.list_runs().items[0]["id"], 20)
        self.assertEqual(client.sync.get_run(20)["id"], 20)
        self.assertEqual(client.sync.dispatch_run(20, mode="queue")["status"], "queued")
        self.assertEqual(client.sync.cancel_run(20)["status"], "cancelled")
        self.assertEqual(client.sync.list_run_items(filters={"sync_run_id": 20}).items[0]["id"], 900)
        self.assertEqual(client.sync.get_run_item(900)["status"], "applied")
        self.assertEqual(client.sync.get_queues()["failed_jobs"], 0)
        self.assertEqual(client.sync.queue_action("retry_failed")["affected"], 2)


if __name__ == "__main__":
    unittest.main()
