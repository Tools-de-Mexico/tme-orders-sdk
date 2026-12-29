from __future__ import annotations

import random
import unittest

from tests.fakes import RecordingTransport, envelope, json_response, paginated_envelope
from tme_orders_sdk import (
    ApiError,
    ClientConfig,
    TmeClient,
    ValidationError,
    paginate,
)
from tme_orders_sdk.exceptions import ApiError as ApiErrorAlias


class PaginationAndEdgeCaseTests(unittest.TestCase):
    def test_empty_pagination_stops_immediately(self) -> None:
        transport = RecordingTransport(
            [paginated_envelope([], current_page=1, per_page=15, total=0, last_page=1)]
        )
        client = TmeClient(base_url="https://api.example.test", transport=transport)
        items = list(client.catalog.brands.iterate())
        self.assertEqual(items, [])
        self.assertEqual(len(transport.requests), 1)

    def test_paginate_invalid_start_page_raises(self) -> None:
        with self.assertRaises(ValueError):
            list(paginate(lambda _p: None, start_page=0))  # type: ignore[arg-type, return-value]

    def test_400_without_error_code_and_422_with_errors_and_error_code(self) -> None:
        transport = RecordingTransport(
            [
                json_response({"message": "Malformed syntax"}, status_code=400),
                json_response(
                    {
                        "message": "Validation failed",
                        "error_code": "VALIDATION_ERROR",
                        "errors": {"email": ["Invalid email"]},
                    },
                    status_code=422,
                ),
            ]
        )
        client = TmeClient(base_url="https://api.example.test", max_retries=0, transport=transport)

        with self.assertRaises(ApiError) as ctx1:
            client.request_json("GET", "/orders")
        self.assertIs(type(ctx1.exception), ApiErrorAlias)

        with self.assertRaises(ValidationError) as ctx2:
            client.request_json("POST", "/orders", json_body={})
        self.assertEqual(ctx2.exception.error_code, "VALIDATION_ERROR")
        self.assertEqual(ctx2.exception.errors, {"email": ["Invalid email"]})

    def test_request_bytes_retries_on_503_and_raises_on_404(self) -> None:
        sleeps: list[float] = []
        transport = RecordingTransport(
            [
                json_response({"message": "Gateway timeout"}, status_code=504),
                json_response({"message": "Not found"}, status_code=404),
            ]
        )
        client = TmeClient(
            config=ClientConfig(base_url="https://api.example.test", max_retries=2),
            transport=transport,
            sleep_fn=sleeps.append,
            rng=random.Random(1),
        )
        with self.assertRaises(ApiError) as ctx:
            client.sync.download_template("nonexistent", "csv")
        self.assertEqual(ctx.exception.status_code, 404)
        self.assertEqual(len(transport.requests), 2)
        self.assertEqual(len(sleeps), 1)


if __name__ == "__main__":
    unittest.main()
