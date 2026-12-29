from __future__ import annotations

import unittest

from tests.fakes import RecordingTransport, envelope, paginated_envelope
from tme_orders_sdk import TmeClient


class ApiKeysTests(unittest.TestCase):
    def test_user_auth_routes_and_bearer_helpers_are_not_exposed(self) -> None:
        client = TmeClient(api_key="tme_admin")
        self.assertFalse(hasattr(client, "auth"))
        self.assertFalse(hasattr(client, "with_token"))

    def test_api_keys_lifecycle(self) -> None:
        transport = RecordingTransport(
            [
                paginated_envelope([{"id": 1, "name": "ERP Key", "key_prefix": "tme_12345678"}], total=1, last_page=1),
                envelope({"id": 1, "name": "ERP Key", "scopes": ["products:read"]}),
                envelope(
                    {
                        "id": 2,
                        "name": "Warehouse Sync",
                        "key_prefix": "tme_abcdef12",
                        "scopes": ["sync:execute", "inventory-stocks:write"],
                        "rate_limit_per_minute": 120,
                        "plain_text_key": "tme_abcdef1234567890",
                    },
                    status_code=201,
                ),
                envelope({"id": 2, "name": "Warehouse Sync Updated", "rate_limit_per_minute": 240}),
                envelope({"id": 2, "is_active": False, "revoked_at": "2026-12-29T00:05:00Z"}),
                envelope(None, status_code=204),
            ]
        )

        client = TmeClient(
            base_url="http://toolsdemexico.net/catalog",
            api_key="tme_admin_key",
            transport=transport,
        )

        page = client.api_keys.list(filters={"is_active": True}, per_page=10)
        self.assertEqual(len(page), 1)
        self.assertIn("filter%5Bis_active%5D=true", transport.requests[0].url)
        self.assertEqual(transport.requests[0].headers["X-API-Key"], "tme_admin_key")
        self.assertNotIn("Authorization", transport.requests[0].headers)

        fetched = client.api_keys.get(1)
        self.assertEqual(fetched["id"], 1)

        created = client.api_keys.create(
            name="Warehouse Sync",
            scopes=["sync:execute", "inventory-stocks:write"],
            description="Syncs stock levels",
            rate_limit_per_minute=120,
            organization_id=5,
            idempotency_key="key-create-1",
        )
        self.assertEqual(created["plain_text_key"], "tme_abcdef1234567890")
        self.assertEqual(transport.requests[2].url, "http://toolsdemexico.net/catalog/api/v1/api-keys")

        updated = client.api_keys.update(2, {"name": "Warehouse Sync Updated", "rate_limit_per_minute": 240})
        self.assertEqual(updated["rate_limit_per_minute"], 240)
        self.assertEqual(transport.requests[3].method, "PUT")

        revoked = client.api_keys.revoke(2)
        self.assertFalse(revoked["is_active"])
        self.assertEqual(transport.requests[4].method, "POST")
        self.assertEqual(transport.requests[4].url, "http://toolsdemexico.net/catalog/api/v1/api-keys/2/revoke")

        client.api_keys.delete(2)
        self.assertEqual(transport.requests[5].method, "DELETE")
        self.assertEqual(transport.requests[5].url, "http://toolsdemexico.net/catalog/api/v1/api-keys/2")


if __name__ == "__main__":
    unittest.main()
