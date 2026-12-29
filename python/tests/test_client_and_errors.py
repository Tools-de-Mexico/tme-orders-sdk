from __future__ import annotations

import json
import random
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from tests.fakes import RecordingTransport, envelope, json_response
from tme_orders_sdk import (
    ApiError,
    AuthenticationError,
    ClientConfig,
    ConflictError,
    DomainRuleError,
    HttpResponse,
    NetworkError,
    NotFoundError,
    PermissionError,
    RateLimitError,
    ServerError,
    TimeoutError,
    TmeClient,
    ValidationError,
)
from tme_orders_sdk.transport import MultipartFile, UrllibTransport, encode_multipart_form_data


class ClientAndErrorTests(unittest.TestCase):
    def test_config_normalizes_base_url_and_validates(self) -> None:
        cfg1 = ClientConfig(base_url="https://orders.toolsdemexico.com/")
        cfg2 = ClientConfig(base_url="https://orders.toolsdemexico.com/api/v1/")
        self.assertEqual(cfg1.normalized_api_base_url(), "https://orders.toolsdemexico.com/api/v1")
        self.assertEqual(cfg2.normalized_api_base_url(), "https://orders.toolsdemexico.com/api/v1")

        with self.assertRaises(ValueError):
            ClientConfig(base_url="   ")
        with self.assertRaises(ValueError):
            ClientConfig(base_url="https://example.com", timeout_seconds=0)
        with self.assertRaises(ValueError):
            ClientConfig(base_url="https://example.com", max_retries=-1)

    def test_auth_headers_and_scoped_client_clones(self) -> None:
        transport = RecordingTransport(
            [
                envelope({"ok": 1}),
                envelope({"ok": 2}),
                envelope({"ok": 3}),
            ]
        )
        base = TmeClient(base_url="https://api.example.test", transport=transport)
        base.request_json("GET", "/settings")
        self.assertNotIn("Authorization", transport.requests[0].headers)
        self.assertNotIn("X-API-Key", transport.requests[0].headers)

        token_client = base.with_token("sanctum-abc")
        token_client.request_json("GET", "/auth/me")
        self.assertEqual(transport.requests[1].headers["Authorization"], "Bearer sanctum-abc")
        self.assertNotIn("X-API-Key", transport.requests[1].headers)

        key_client = token_client.with_api_key("tme_secret123", api_key_header="bearer")
        key_client.request_json("GET", "/products")
        self.assertEqual(transport.requests[2].headers["Authorization"], "Bearer tme_secret123")

        # Context manager closes transport
        with key_client:
            pass
        self.assertTrue(transport.closed)

    def test_envelope_unwrapping_and_no_content(self) -> None:
        transport = RecordingTransport(
            [
                envelope({"id": 5, "name": "Makita"}, request_id="req-999"),
                HttpResponse(status_code=204, headers={"X-Request-Id": "req-del"}, body=b""),
            ]
        )
        client = TmeClient(base_url="https://api.example.test", api_key="tme_abc", transport=transport)

        res = client.request_json("GET", "/brands/5", headers={"X-Request-Id": "req-999"})
        self.assertEqual(res.data, {"id": 5, "name": "Makita"})
        self.assertEqual(res.meta.request_id, "req-999")
        self.assertEqual(transport.requests[0].headers["X-API-Key"], "tme_abc")

        deleted = client.request_json("DELETE", "/brands/5")
        self.assertIsNone(deleted.data)
        self.assertEqual(deleted.status_code, 204)
        self.assertEqual(deleted.meta.request_id, "req-del")

    def test_error_hierarchy_mapping(self) -> None:
        cases: list[tuple[int, dict[str, object], dict[str, str], type[ApiError]]] = [
            (401, {"message": "API key has been revoked.", "error_code": "API_KEY_REVOKED"}, {}, AuthenticationError),
            (403, {"message": "Forbidden."}, {}, PermissionError),
            (404, {"message": "Not found."}, {}, NotFoundError),
            (409, {"message": "Already exists.", "error_code": "DUPLICATE_ENTRY"}, {}, ConflictError),
            (
                422,
                {"message": "The given data was invalid.", "errors": {"name": ["The name field is required."]}},
                {},
                ValidationError,
            ),
            (
                422,
                {"message": "Order cannot transition.", "error_code": "INVALID_STATUS_TRANSITION"},
                {},
                DomainRuleError,
            ),
            (
                400,
                {"message": "Bad order payload.", "error_code": "INVALID_ORDER_STATE"},
                {},
                DomainRuleError,
            ),
            (
                429,
                {"message": "API key rate limit exceeded.", "error_code": "RATE_LIMIT_EXCEEDED", "retry_after": 12},
                {"Retry-After": "12", "X-RateLimit-Limit": "60", "X-RateLimit-Remaining": "0"},
                RateLimitError,
            ),
            (500, {"message": "Internal server error."}, {}, ServerError),
            (405, {"message": "Method not allowed."}, {}, ApiError),
        ]

        for status, payload, headers, expected_cls in cases:
            transport = RecordingTransport([json_response(payload, status_code=status, headers=headers)])
            client = TmeClient(base_url="https://api.example.test", max_retries=0, transport=transport)
            with self.assertRaises(expected_cls) as ctx:
                client.request_json("GET", "/orders/1")
            exc = ctx.exception
            self.assertEqual(exc.status_code, status)
            self.assertEqual(exc.request_id, "req-test-123")
            if isinstance(exc, ValidationError):
                self.assertEqual(exc.errors, {"name": ["The name field is required."]})
            if isinstance(exc, RateLimitError):
                self.assertEqual(exc.retry_after, 12.0)
                self.assertEqual(exc.rate_limit, 60)
                self.assertEqual(exc.rate_limit_remaining, 0)
            if status == 409:
                self.assertIsInstance(exc, DomainRuleError)

    def test_retry_on_429_503_and_transport_errors(self) -> None:
        sleeps: list[float] = []
        transport = RecordingTransport(
            [
                json_response(
                    {"message": "Too many requests", "retry_after": 3},
                    status_code=429,
                    headers={"Retry-After": "3"},
                ),
                json_response({"message": "Bad gateway"}, status_code=503),
                NetworkError("connection reset"),
                envelope({"id": 1, "name": "Recovered"}),
            ]
        )
        client = TmeClient(
            config=ClientConfig(
                base_url="https://api.example.test",
                max_retries=3,
                retry_backoff_base_seconds=0.5,
                retry_max_delay_seconds=10.0,
            ),
            transport=transport,
            sleep_fn=sleeps.append,
            rng=random.Random(0),
        )

        res = client.request_json("GET", "/products/1")
        self.assertEqual(res.data["name"], "Recovered")
        self.assertEqual(len(transport.requests), 4)
        self.assertEqual(sleeps[0], 3.0)
        self.assertGreater(sleeps[1], 0.0)
        self.assertGreater(sleeps[2], 0.0)

    def test_post_retry_requires_idempotency_key(self) -> None:
        # Without idempotency key: POST must not retry on 503
        sleeps: list[float] = []
        transport = RecordingTransport(
            [
                json_response({"message": "Unavailable"}, status_code=503),
                envelope({"id": 99}),
            ]
        )
        client = TmeClient(
            base_url="https://api.example.test",
            max_retries=2,
            transport=transport,
            sleep_fn=sleeps.append,
        )
        with self.assertRaises(ServerError):
            client.request_json("POST", "/orders", json_body={"order_type": "sales_order"})
        self.assertEqual(len(transport.requests), 1)
        self.assertEqual(sleeps, [])

        # With idempotency key: POST retries safely
        transport2 = RecordingTransport(
            [
                TimeoutError("timed out"),
                json_response({"message": "Rate limit", "retry_after": 1}, status_code=429),
                envelope({"id": 99}),
            ]
        )
        client2 = TmeClient(
            base_url="https://api.example.test",
            max_retries=2,
            transport=transport2,
            sleep_fn=sleeps.append,
        )
        res = client2.request_json(
            "POST",
            "/orders",
            json_body={"order_type": "sales_order"},
            idempotency_key="idem-123",
        )
        self.assertEqual(res.data, {"id": 99})
        self.assertEqual(len(transport2.requests), 3)
        self.assertEqual(transport2.requests[0].headers["Idempotency-Key"], "idem-123")

    def test_urllib_transport_loopback_roundtrip_and_multipart(self) -> None:
        captured: dict[str, object] = {}

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:  # noqa: N802
                length = int(self.headers.get("Content-Length", "0"))
                captured["path"] = self.path
                captured["content_type"] = self.headers.get("Content-Type")
                captured["api_key"] = self.headers.get("X-API-Key")
                captured["body"] = self.rfile.read(length)
                payload = json.dumps(
                    {
                        "data": {"disk": "public", "path": "catalog/products/test.webp"},
                        "meta": {"request_id": "req-loop", "timestamp": "2026-12-29T00:00:00Z"},
                    }
                ).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("X-Request-Id", "req-loop")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def do_GET(self) -> None:  # noqa: N802
                if self.path.startswith("/api/v1/sync/templates"):
                    raw = b"id,name\n1,Drill\n"
                    self.send_response(200)
                    self.send_header("Content-Type", "text/csv")
                    self.send_header("X-Request-Id", "req-csv")
                    self.send_header("Content-Length", str(len(raw)))
                    self.end_headers()
                    self.wfile.write(raw)
                    return

                err = json.dumps({"message": "Invalid query", "error_code": "BAD_QUERY"}).encode("utf-8")
                self.send_response(400)
                self.send_header("Content-Type", "application/json")
                self.send_header("X-Request-Id", "req-err")
                self.send_header("Content-Length", str(len(err)))
                self.end_headers()
                self.wfile.write(err)

            def log_message(self, format: str, *args: object) -> None:  # noqa: A002
                return None

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            client = TmeClient(
                base_url=f"http://127.0.0.1:{port}",
                api_key="tme_loopback",
                transport=UrllibTransport(),
            )
            uploaded = client.catalog.products.upload_image(
                10,
                b"WEBPBYTES",
                filename="drill.webp",
                content_type="image/webp",
            )
            self.assertEqual(uploaded["path"], "catalog/products/test.webp")
            self.assertEqual(captured["path"], "/api/v1/products/10/image")
            self.assertEqual(captured["api_key"], "tme_loopback")
            self.assertIn("multipart/form-data; boundary=", str(captured["content_type"]))
            self.assertIn(b"WEBPBYTES", bytes(captured["body"]))  # type: ignore[arg-type]

            csv_bytes = client.sync.download_template("products", "csv")
            self.assertEqual(csv_bytes, b"id,name\n1,Drill\n")

            with self.assertRaises(DomainRuleError) as exc_ctx:
                client.catalog.products.get(999)
            self.assertEqual(exc_ctx.exception.error_code, "BAD_QUERY")
            self.assertEqual(exc_ctx.exception.request_id, "req-err")
        finally:
            server.shutdown()
            server.server_close()

    def test_encode_multipart_form_data_format(self) -> None:
        body, content_type = encode_multipart_form_data(
            {"source": "erp", "entity": None},
            [MultipartFile(field_name="file", filename="rows.ndjson", content=b'{"a":1}\n', content_type="application/x-ndjson")],
            boundary="testboundary",
        )
        self.assertEqual(content_type, "multipart/form-data; boundary=testboundary")
        self.assertIn(b'name="source"\r\n\r\nerp\r\n', body)
        self.assertNotIn(b"entity", body)
        self.assertIn(b'filename="rows.ndjson"', body)
        self.assertIn(b'Content-Type: application/x-ndjson', body)
        self.assertTrue(body.endswith(b"--testboundary--\r\n"))


if __name__ == "__main__":
    unittest.main()
